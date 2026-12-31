"""Development-only T03 synthetic water response and isolated disposal path.

All inventories and mass-equivalent displacements are in integer micrograms.
Pressure is dimensionless. No equipment interface or calibrated fluid constants.
"""

from dataclasses import asdict, dataclass, replace
from enum import Enum
from math import exp, hypot, pi, sin
from random import Random

from .gravimetry import Inventory, Location as L, review
from .water_station import (
    B1_BASE,
    B1_R,
    B1_TOP,
    HZ,
    SOURCE_X,
    START_WATER,
    TARGET_X,
    TASK,
    Balance,
    Station,
)

PROFILES = ("normal", "slow", "vibration", "bias", "low", "missing", "rim")
EXTRA = ("over", "false_over")
WASTE_X, WASTE_R, WASTE_BASE = -11, 10, 5
STROKE = 1_150_000


class Sink(Enum):
    WASTE = "waste"


@dataclass(frozen=True)
class WaterLedger(Inventory):
    """Only this water fixture permits a return from the cup or collection in W1."""

    waste: int = 0

    def move(self, start, end, ug):
        if (start, end) not in ((L.INSIDE, L.TOOL), (L.TRANSIT, Sink.WASTE)):
            return super().move(start, end, ug)
        if type(ug) is not int or ug <= 0:
            raise ValueError("Invalid water transfer")
        return replace(
            self,
            **{
                start.value: getattr(self, start.value) - ug,
                end.value: getattr(self, end.value) + ug,
            },
        )


class LoadCell(Balance):
    offset = 0
    contact = False

    def read(self, gain):
        return super().read(gain + self.offset, self.contact)


def recovery_request(first, second):
    """The two observations must be independent, non-overlapping stable windows."""
    if review(TASK, first) == review(TASK, second) == "over":
        return second.net_ug - TASK.target_ug
    return 0


class ResponseStation(Station):
    def __init__(self, scenario="normal", seed=42, rule="B"):
        if scenario not in PROFILES + EXTRA or rule not in ("A", "B", "C"):
            raise ValueError((scenario, rule))
        super().__init__("normal", seed)
        self.scenario, self.rule = scenario, rule
        self.balance = LoadCell(seed)
        self.inventory = WaterLedger(12_000_000 if scenario == "low" else START_WATER)
        # Independent streams keep the paired apparatus identical before intervention.
        rng = Random(seed + 1000)
        slow = scenario == "slow"
        self.tau = rng.uniform(0.38, 0.52) if slow else rng.uniform(0.07, 0.11)
        self.alpha = 1 - exp(-1 / (HZ * self.tau))
        self.film = rng.randint(12000, 18000) if slow else rng.randint(5000, 9000)
        self.delivery = 1.14 if scenario == "over" else self.gain
        self.gain = 1  # Parent accounts for parcels after the response model.
        self.noise = Random(seed + 2000)
        self.suction = self.compression = self.recovered = self.stroke = 0
        self.wet_ticks = 0
        self.deflected = False
        self.bulk_start = self.settle_start = None
        self.recovery = self.wait_ticks = 0
        self.first = None
        self.corrections = []
        self.stop = None

    def _destination(self, x, y):
        if hypot(x - WASTE_X, y) < WASTE_R:
            return WASTE_BASE + self.inventory.waste / (
                1000 * pi * WASTE_R**2
            ), Sink.WASTE
        return super()._destination(x, y)

    def _travel_allowed(self, x, y, z):
        if self.phase in ("dip", "recover", "withdraw"):
            return hypot(x - TARGET_X, y) < B1_R - 6 and z > B1_BASE + 0.5
        return super()._travel_allowed(x, y, z)

    def _sensors(self, x, y, z):
        k = len(self.frames)
        at_receiver = hypot(x - TARGET_X, y) < B1_R
        level = self._destination(x, y)[0] if at_receiver else self.level
        gap = level - z if at_receiver or hypot(x - SOURCE_X, y) < 10 else -100
        self.cap = gap > self.noise.uniform(-0.15, 0.15)
        self.wet_ticks = self.wet_ticks + 1 if gap > self.noise.uniform(0, 0.2) else 0
        self.contact = None if self.scenario == "missing" else self.wet_ticks >= 3
        self.balance.contact = at_receiver and z <= B1_TOP + 2
        if self.phase == "bulk" and self.bulk_start is None:
            self.bulk_start = k
        if self.phase == "settle" and self.settle_start is None:
            self.settle_start = k
        if self.bulk_start is not None:
            self.balance.offset = {"bias": 24000, "false_over": 120000}.get(
                self.scenario, 0
            )
        if self.scenario == "vibration" and self.settle_start is not None:
            t = (k - self.settle_start) / HZ
            self.balance.offset = 50000 * sin(4 * pi * t) * exp(-1.65 * t)

    def _response(self, pending):
        return pending if pending < 30 else round(self.alpha * pending)

    def _liquid(self, take, release, deflect):
        x, y, z = self.tip
        self._sensors(x, y, z)
        # The two chambers store *unfulfilled commands*, never extra water.
        self.stroke += take - release
        self.suction += take
        draw = self._response(self.suction)
        self.suction -= draw
        if self.phase == "recover":
            if draw:
                if not B1_BASE < z < self._destination(x, y)[0]:
                    raise RuntimeError("Dry recovery")
                self.inventory = self.inventory.move(L.INSIDE, L.TOOL, draw)
                self.recovered += draw
            draw = 0
        self.compression += round(release * self.delivery)
        out = self._response(self.compression)
        self.compression -= out
        out = min(out, max(0, self.inventory.tool - self.film))
        self.deflected |= deflect
        if self.phase == "dump":
            if hypot(x - WASTE_X, y) >= WASTE_R - 6:
                raise RuntimeError("Waste port not aligned")
            # End-stop purge leaves the model's irreducible wet film.
            out = min(6000, max(0, self.inventory.tool - self.film))
            self.stroke = max(0, self.stroke - 6000)
        if out and self.phase != "dump" and hypot(x - TARGET_X, y) >= B1_R - 6:
            raise RuntimeError("Discharge outside receiver")
        return super()._liquid(draw, out, self.deflected and self.phase != "dump")

    def tick(self, **kwargs):
        super().tick(**kwargs)
        self.pressure = (self.compression - self.suction) / STROKE + self.noise.uniform(
            -0.001, 0.001
        )
        self.frames[-1].update(
            cap=self.cap,
            contact=self.contact,
            pressure=round(self.pressure, 6),
            waste=self.inventory.waste,
            recovered=self.recovered,
            stroke=max(0, self.stroke),
            request=self.recovery or (self.corrections[-1] if self.corrections else 0),
        )

    def _sample(self):
        self.move("lower", SOURCE_X, 27, 75)
        if not (self.cap and self.contact):
            self.stop = "level"
            return
        self.phase = "sample"
        for _ in range(100):
            self.tick(take=STROKE // 100)
        if self.rule != "A":
            while abs(self.pressure) >= 0.03 and self.wait_ticks < 2 * HZ:
                self.hold("relax", 1)
                self.wait_ticks += 1
            if abs(self.pressure) >= 0.03:
                self.stop = "timeout"
        # Closing the inlet cancels the rest of the stroke, not any water.
        self.suction = 0

    def _recover(self):
        first = self.evidence
        self.settle("confirm")
        self.recovery = recovery_request(first, self.evidence)
        if not self.recovery:
            self.stop = "disagree"
            return
        self.move("dip", TARGET_X, B1_BASE + 1.1, 62)
        if self.cap and self.contact:
            self.phase = "recover"
            for i in range(40):
                self.tick(take=(i + 1) * self.recovery // 40 - i * self.recovery // 40)
            self.hold("recover", 35)
            self.suction = 0
        else:
            self.stop = "level"
        self.move("withdraw", TARGET_X, 73, 75)

    def _deliver(self):
        self.move("lift", SOURCE_X, 73, 65)
        self.move("transfer", TARGET_X, 73, 120)
        self.move("align", TARGET_X, 57, 35)
        self.dispense("bulk", 920_000, 40, 4)
        result = self.settle("settle")
        self.first = self.evidence.net_ug
        while result == "under" and len(self.corrections) < 2:
            deficit = TASK.target_ug - self.evidence.net_ug
            self.corrections.append(deficit)
            self.hold("feedback", HZ)
            self.dispense("trim", deficit, 8, 9)
            result = self.settle("recheck")
        # Close the outlet before moving. Never carry an outstanding delivery.
        self.compression = 0
        if result == "over" and self.rule == "C":
            self._recover()
        if result == "wait":
            self.stop = "unstable"
        self.move("clear", TARGET_X, 73, 40)
        self.move("toWaste", WASTE_X, 73, 83)
        self.move("dock", WASTE_X, 49, 40)
        self.hold("dump", 2 * HZ)
        self.move("retract", WASTE_X, 78, 50)
        self.settle("verify")

    def run(self):
        if self.frames:
            raise RuntimeError("Single-use trial")
        self.hold("weigh", 65)
        self.balance.tare()
        self.hold("zero", 40)
        self._sample()
        if self.stop:
            self.move("retract", SOURCE_X, 73, 65)
        else:
            self._deliver()
        self.hold("inspect", 60)
        decision = self.stop or review(TASK, self.evidence)
        failures = self.inventory.audit(TASK, "B1", self.evidence)
        if self.stop:
            failures += (self.stop,)
        verdict = "fail" if failures else "pass"
        self.frames.extend([dict(self.frames[-1], stage=verdict) for _ in range(100)])
        return dict(
            scenario=self.scenario,
            rule=self.rule,
            seed=self.seed,
            hz=HZ,
            task=asdict(TASK)
            | {"material": TASK.material.value, "receiver": TASK.receiver.value},
            tau_s=self.tau,
            film_ug=self.film,
            gain=self.delivery,
            simulation_s=round(self.data.time, 3),
            wait_s=self.wait_ticks / HZ,
            first=self.first,
            corrections=self.corrections,
            recovery=self.recovery,
            decision=decision,
            failures=failures,
            frames=self.frames,
        )
