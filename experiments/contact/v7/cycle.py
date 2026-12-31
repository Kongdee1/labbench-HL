"""No drives. Reuse v6's sensed opening strategy, then test departure and return."""

from math import radians, degrees, ceil, dist, sin, cos
from random import Random
from ..v6.contact import CFG, OPEN_Z, rotate
from ..v6.control import LOAD_STOP, Follow
from ..v6.run import position
from .model import DT, RackCap

PARK = -25.0
DWELL = 5.0
MAX_STEP = 0.20
PRESTOP = 29.4
PRESS_TARGET = 26.0


class Cycle:
    def __init__(self, case, leaf, seed, trace=None):
        self.offset, release, rest, tau = case
        self.body = RackCap(release, rest, tau, leaf)
        self.rng = Random(seed)
        self.trace = trace
        self.count = 0
        self.tool = None
        self.stage = "entry"
        self.out = {}
        err = CFG["camera_mm"]
        _, r, _ = position(0, OPEN_Z, self.offset)
        self.ctrl = Follow(r + Random(seed + 10000).uniform(-err, err))

    def observe(self):
        e = CFG["noise_angle_deg"]
        return degrees(self.body.angle) + self.rng.uniform(-e, e)

    def step(self, p, stage, closing=False, seat=None):
        if self.tool is not None:
            assert dist(self.tool, p) < MAX_STEP + 1.0e-6
        self.tool = p
        self.stage = stage
        f, g = self.body.step(p, closing, seat)
        self.count += 1
        if self.trace is not None:
            self.trace.append(
                (
                    stage,
                    *p,
                    degrees(self.body.angle),
                    f,
                    self.body.leaf.deflection(self.body.angle)
                    if self.body.leaf
                    else 0.0,
                    int(self.body.latched),
                )
            )
        if g <= 0:
            raise Stop("interference")
        e = CFG["noise_force_N"]
        measured = f + self.rng.uniform(-e, e)
        if max(f, measured) >= LOAD_STOP:
            raise Stop("load_stop")
        return measured

    def line(self, target, stage, closing=False):
        start = self.tool
        n = max(1, ceil(dist(start, target) / MAX_STEP))
        for i in range(1, n + 1):
            self.step(
                tuple(a + (b - a) * i / n for a, b in zip(start, target)),
                stage,
                closing,
            )

    def point(self, a, z, u):
        x, y, h = self.offset
        r, v = rotate(u, z, a)
        return x, r - y + self.ctrl.correction, v + h

    def open(self):
        ctrl = self.ctrl
        first = self.point(0, OPEN_Z + ctrl.rise, 8.7 + ctrl.outward)
        self.step((PARK, *first[1:]), "entry")
        self.line(first, "entry")
        for _ in range(1400):
            f = self.step(
                self.point(ctrl.phase, OPEN_Z + ctrl.rise, 8.7 + ctrl.outward), "open"
            )
            if f >= PRESTOP:
                raise Stop("prestop")
            reason = ctrl.update(f, self.observe())
            if reason:
                break
        else:
            raise Stop("timeout")
        if self.body.latched or degrees(self.body.angle) < 109.8:
            raise Stop("short_open")
        self.out.update(
            open_deg=degrees(self.body.angle), open_peak_N=self.body.max_load
        )
        # Unload along the observed lid normal before withdrawing along -X.
        x, r, z = self.tool
        a = radians(self.observe())
        self.line((x, r + sin(a), z - cos(a)), "clear")
        self.line((PARK, r + sin(a), z - cos(a)), "leave")
        self.line((PARK, 0.0, 38.0), "leave")
        low = degrees(self.body.angle)
        for _ in range(round(DWELL / DT)):
            f = self.step(self.tool, "away")
            assert abs(f) <= CFG["noise_force_N"]
            low = min(low, degrees(self.body.angle))
        self.out.update(
            min_away_deg=low, return_deg=degrees(self.body.angle), held=low >= 90
        )

    def close(self, seat):
        # Remap from the camera observation; the controller has no detent state.
        self.body.max_load = 0.0
        a = radians(self.observe())
        approach = self.point(a, 4.4, 8.35)
        self.line((PARK, *approach[1:]), "return", True)
        self.line(approach, "return", True)
        z = 4.4
        for _ in range(1900):
            f = self.step(self.point(a, z, 8.35), "press", True, seat)
            # Only measurement feedback drives this policy. The closure
            # threshold is a plant parameter unknown to the controller.
            if f >= PRESTOP:
                raise Stop("prestop")
            if a == 0 and f > 0.8:
                break
            if z > 3.0:
                z = max(3.0, z - 0.015)
            elif a > 0:
                a = max(0.0, a - radians(0.09 if f > 2 else 0.18))
            else:
                z -= 0.006
        else:
            raise Stop("timeout")
        self.out["sweep_peak_N"] = self.body.max_load
        for _ in range(240):
            z -= 0.005
            f = self.step(self.point(0, z, 8.35), "seat", True, seat)
            if f >= PRESS_TARGET:
                break
        self.out["down_deg"] = degrees(self.body.angle)
        self.out["seat_peak_N"] = self.body.max_load
        self.line(self.point(0, 4.5, 8.35), "release", True)
        self.line((PARK, *self.tool[1:]), "release", True)
        for _ in range(round(1.0 / DT)):
            self.step(self.tool, "check", True)
        self.out["closed"] = self.body.latched and degrees(self.body.angle) < 1.0
        if not self.out["closed"]:
            raise Stop("not_latched")

    def run(self, seat):
        try:
            self.open()
            self.close(seat)
            reason = "ok" if self.out["held"] else "rebounded"
        except Stop as e:
            reason = str(e)
        return dict(
            **self.out,
            stop=reason,
            stage=self.stage,
            final_deg=degrees(self.body.angle),
            peak_dx_mm=self.body.peak_dx,
            steps=self.count,
        )


class Stop(Exception):
    pass
