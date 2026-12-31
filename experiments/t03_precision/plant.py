"""T03-P1 synthetic mass events, instrument rendering and independent scorer.

No robot driver. Commands and all ledger entries are integer micrograms.
"""

from dataclasses import dataclass
from math import exp
from random import Random
import numpy as np

from labbench.gravimetry import (
    Evidence,
    Task,
    Material,
    Receiver,
    Inventory,
    Location as L,
)

GROUPS = ("water", "slow", "beads", "bursts", "shift")
FAULTS = ("main", "both", "all", "blank", "rim", "wrong")
DIGITS = (0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F)


def glyphs():
    out = np.zeros((10, 13, 10), dtype=np.uint8)
    for i, bits in enumerate(DIGITS):
        for bit, (x, y, w, h) in enumerate(
            (
                (2, 0, 5, 2),
                (7, 2, 2, 4),
                (7, 7, 2, 4),
                (2, 11, 5, 2),
                (0, 7, 2, 4),
                (0, 2, 2, 4),
                (2, 5, 5, 2),
            )
        ):
            if bits & (1 << bit):
                out[i, y : y + h, x : x + w] = 1
    return out


GLYPH = glyphs()


def display(values, stable, valid, pose):
    """Render 3 five-digit meters in mg, one decimal. No metadata in RGB."""
    x, y, light = pose
    face = np.zeros((60, 76), dtype=np.uint8)
    face[y : y + 3, x : x + 3] = 1
    face[y : y + 3, x + 14 : x + 18] = stable
    face[y : y + 3, x + 29 : x + 33] = valid
    for row, v in enumerate(values):
        if v is None:
            continue
        top = y + 5 + row * 16
        digits = f"{max(0,min(99999,round(v/100))):05}"
        for j, d in enumerate(digits):
            left = x + j * 11
            face[top : top + 13, left : left + 10] = GLYPH[int(d)]
        face[top + 11 : top + 13, x + 42 : x + 44] = 1
    palette = np.array([(14, 28, 40), (light // 2, light, light - 24)], dtype=np.uint8)
    return palette[face]


@dataclass(frozen=True)
class Scene:
    group: str
    seed: int
    target: int
    water: bool
    gain: float
    factor: float
    change: int
    quantum: int
    lag: float
    delay: float
    pose: tuple
    biases: tuple
    fault: str


def sample(group, seed, test=False, fault=""):
    if group not in GROUPS or fault not in ("", *FAULTS):
        raise ValueError((group, fault))
    rng = Random(seed)
    water = group in ("water", "slow") or (group == "shift" and rng.random() < 0.5)
    target = rng.choice((500000, 1000000, 2000000))
    slow = group == "slow"
    span = (0.26 if test else 0.16) if not water else (0.19 if test else 0.11)
    gain = rng.uniform(1 - span, 1 + span)
    if slow:
        gain *= 0.89
    quantum = 1 if water else rng.randint(35, 180 if test else 115)
    factor = 1.0
    if group == "shift":
        magnitude = rng.uniform(0.15, 0.30) if test else rng.uniform(0.08, 0.16)
        factor += rng.choice((-1, 1)) * magnitude
    change = rng.choice((2, 3, 4) if test else (2, 3))
    lag = rng.uniform(0.06, 0.23 if test else 0.16)
    delay = rng.uniform(0.15, 1.9 if slow else (0.85 if test else 0.55))
    pose = (
        rng.randint(2, 12 if test else 6),
        rng.randint(1, 8 if test else 4),
        rng.randint(155 if test else 190, 255),
    )
    biases = tuple(rng.uniform(-110, 110) for _ in range(3))
    return Scene(
        group,
        seed,
        target,
        water,
        gain,
        factor,
        change,
        quantum,
        lag,
        delay,
        pose,
        biases,
        fault,
    )


class Fixture:
    """Fixed B1. The virtual tool is preloaded. All waste is terminal."""

    def __init__(self, scene):
        self.s = scene
        self.ledger = Inventory(source=0, tool=4_000_000)
        self.waste = 0
        self.time = 0.0
        self.count = self.reverse = self.waits = 0
        self.false_reverse = False
        self.filtered = [0.0, 0.0, 0.0]
        self.pending = 0
        self.stable = True
        self.values = (0, 0, 0)
        self.id = "B1"
        self.valid = True

    def frame(self):
        return display(self.values, self.stable, self.valid, self.s.pose).tobytes()

    def _land(self, amount):
        if not amount:
            return
        if self.id != "B1":
            self.ledger = self.ledger.move(L.TRANSIT, L.OTHER, amount)
            return
        if self.s.fault == "rim" and not self.ledger.on_target_exterior:
            smear = min(15000, amount)
            self.ledger = self.ledger.move(L.TRANSIT, L.OUTSIDE, smear)
            amount -= smear
        if amount:
            self.ledger = self.ledger.move(L.TRANSIT, L.INSIDE, amount)

    def advance(self, act):
        s = self.s
        if type(act) is not int or abs(act) > 3_000_000:
            return "invalid"
        if act and (not self.stable or self.pending):
            return "unsettled"
        if act < 0:
            if not s.water or self.reverse or -act > self.ledger.inside_target:
                return "invalid_return"
            self.false_reverse = self.ledger.inside_target <= s.target + s.target // 500
            self.reverse += 1
            rng = Random(s.seed + 0x5000)
            taken = min(
                self.ledger.inside_target, round(-act * rng.uniform(0.97, 1.03))
            )
            self.ledger = Inventory(
                **(
                    vars(self.ledger)
                    | {"inside_target": self.ledger.inside_target - taken}
                )
            )
            self.waste += taken
            self.time += 2.0
        elif act:
            self.count += 1
            if self.count > 8:
                return "budget"
            rng = Random(s.seed + 0x1000 + self.count)
            gain = s.gain * (s.factor if self.count >= s.change else 1)
            gain *= 1 + rng.gauss(0, 0.009 if s.water else 0.027)
            amount = max(0, round(act * gain / s.quantum)) * s.quantum
            if s.group == "bursts":
                # Some pulses bridge completely, others discharge a small clump.
                if rng.random() < 0.085:
                    amount = 0
                elif rng.random() < 0.20:
                    amount += rng.randint(1, 6) * s.quantum
            amount = min(amount, self.ledger.tool)
            if amount:
                self.ledger = self.ledger.move(L.TOOL, L.TRANSIT, amount)
                if s.fault == "wrong":
                    self.id = "B2"
                self.pending = round(amount * rng.uniform(0.02, 0.15))
                self._land(amount - self.pending)
            self.time += 0.25 + act / 1_000_000
        else:
            self.waits += 1
        # Tail falls after the first parcel. Meter response is integrated
        # analytically up to the start of a fresh one-second 10 Hz window.
        delay = s.delay if self.pending else 0.0
        early = self.ledger.pan_gain_ug
        self._land(self.pending)
        self.pending = 0
        self.time += delay + 1.45
        pan = self.ledger.pan_gain_ug
        loss = 4_000_000 - self.ledger.tool - self.waste
        if sum(vars(self.ledger).values()) + self.waste != 4_000_000:
            raise ArithmeticError("non-conserving transfer")
        rng = Random(
            s.seed + 0x9000 + self.count * 128 + self.waits + self.reverse * 64
        )
        self.valid = self.id == "B1" and self.ledger.on_target_exterior < 5000
        self.stable = True
        values = []
        for i, load in enumerate((pan, pan, loss)):
            tau = s.lag * (1 + 0.08 * i)
            raw = self.filtered[i]
            first = early if i < 2 else load
            raw = first + (raw - first) * exp(-delay / tau)
            raw = load + (raw - load) * exp(-0.45 / tau)
            decay = exp(-0.1 / tau)
            offset = s.biases[i] + (
                120000 if i < {"main": 1, "both": 2, "all": 3}.get(s.fault, 0) else 0
            )
            readings = []
            for j in range(11):
                if j:
                    raw = load + (raw - load) * decay
                readings.append(
                    round((raw + offset + rng.uniform(-130, 130)) / 100) * 100
                )
            self.filtered[i] = raw
            if max(readings) - min(readings) > 2000:
                self.stable = False
            values.append(readings[-1] if not (s.fault == "blank" and i == 2) else None)
        self.values = tuple(values)
        if self.time > 60:
            return "time"
        return None

    def score(self, divisor):
        task = Task(
            Material.LIQUID if self.s.water else Material.GRANULES,
            Receiver.BEAKER,
            "B1",
            self.s.target,
            self.s.target // divisor,
            10_000_000,
        )
        evidence = Evidence(self.id, self.values[0], self.stable, True, self.valid)
        return self.ledger.audit(task, self.id, evidence)


def trial(scene, policy, frames=None):
    env = Fixture(scene)
    clocked = policy(scene.target, scene.water)
    actions = []
    outcome = "budget"
    for _ in range(48):
        pixels = env.frame()
        try:
            act = clocked(pixels)
        except Exception as exc:
            outcome = "exception_" + type(exc).__name__
            break
        if frames is not None:
            frames.append((pixels, env.time, act, env.ledger.inside_target, env.values))
        actions.append(str(act))
        if act in ("accept", "reject"):
            outcome = act
            break
        error = env.advance(act)
        if error:
            outcome = error
            break
    fine, wide = env.score(500), env.score(100)
    accept = outcome == "accept"
    return dict(
        ok=int(accept and not fine),
        wide=int(accept and not wide),
        error=env.ledger.inside_target - scene.target,
        time=round(env.time, 4),
        moves=env.count + env.reverse,
        waits=env.waits,
        waste=env.waste,
        false_accept=int(accept and bool(fine)),
        false_reverse=int(env.false_reverse),
        outcome=outcome,
        flags="|".join(fine),
        actions=" ".join(actions),
    )
