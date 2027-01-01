"""Continuous empty-part contacts. Reuse the complete frozen v5 substep and safety loop."""

from collections import deque
from dataclasses import asdict
from math import sin, cos, radians
import numpy as np
import mujoco as mj
from ..v3.motion import Path, cartridge
from ..v3.model import PARK, Y, LIMIT, OFFSET, SPEC, dims, SUB
from ..v4.cell import pairs
from ..v5.cell import Cell as Frozen, Fit, SENSOR
from ..v5.motion import flip, transfer
from ..v5.model import radius
from .model import (
    AGE,
    CFG,
    DRIVE,
    REF,
    ZERO,
    make,
    initialize,
    displace,
    marker_sample,
    estimate,
    accept,
    select,
    worn,
    WearMeter,
)

TARGET = CFG["stroke_mm"] - OFFSET


class Stroke(Path):
    def __init__(self, ctrl, pose):
        super().__init__(ctrl)
        self.pose = pose

    def move(self, name, xyz=None, *args, **kwargs):
        if xyz is not None:
            x, y, z = xyz
            if name in ("engage", "touch", "pry", "press", "unload"):
                x += CFG["stroke_mm"]
            # Only fixture-frame targets move. Preserve the rack and the park pose.
            if name not in ("clear", "home", "retreat") and y > Y / 2:
                dx, dy, dz, angle = self.pose
                a = radians(angle)
                x, y = (
                    x * cos(a) + dx + sin(a) * (Y - y),
                    Y + dy + sin(a) * x + cos(a) * (y - Y),
                )
                z += dz
            xyz = x, y, z
        super().move(name, xyz, *args, **kwargs)


def read_axis(metres):
    res = CFG["encoder_resolution_mm"]
    return round(round(metres * 1000 / res) * res, 6)


def gate(x, pose):
    if not accept(pose):
        return "datum"
    if x is None or abs(x - TARGET - pose[0]) > LIMIT["xy"]:
        return "encoder"
    return "ok"


class Monitored:
    def __init__(self, cell, path):
        self.cell, self.path = cell, path

    def rows(self):
        c = self.cell
        samples = deque(maxlen=2)
        previous = None
        for name, ctrl in self.path.rows():
            if name == "touch" and previous == "engage":
                x, packet, tick = samples[0]
                pose = estimate(packet, REF["age_ms"])
                verdict = gate(x, pose)
                c.guard = dict(
                    x_mm=x,
                    markers=packet,
                    stamp=tick,
                    at=c.sensor.clock,
                    verdict=verdict,
                )
                if verdict != "ok":
                    # Retain the last command. Let the original contact logic observe the stop.
                    yield "held", c.d.ctrl.copy()
                    return
            if c.slip and name == "align":
                t = min(1.0, c.sensor.clock / 512)
                displace(c.d, tuple(x * t * t * (3 - 2 * t) for x in c.slip))
            yield name, ctrl
            if name == "engage":
                x = None if c.channel == "axis_loss" else read_axis(c.d.qpos[10])
                samples.append((x, marker_sample(c.d), c.sensor.clock))
            previous = name


class Cell(Frozen):
    def __init__(
        self,
        kind,
        params,
        variant,
        loads=None,
        fault="",
        raw=Fit(),
        delay_ms=SENSOR["delay_ms"],
        hz=DRIVE["pole_hz"],
        pose=ZERO,
        slip=None,
        channel="",
        wear=0.0,
        accumulate=False,
    ):
        self.kind, self.params, self.variant, self.fault = kind, params, variant, fault
        self.loads = loads or SPEC["loads"]["nominal"]
        self.delay, self.noise = delay_ms, SENSOR["noise_N"]
        self.s = dims(kind)[0]
        self.selected = select(kind, raw)
        self.hz, self.slip, self.channel = hz, slip, channel
        self.accumulate = accumulate
        self.total = 0.0
        self.sensor = None
        self.mode, self.latched, self.visits = "source", True, 0
        self.load = [0.0] * 14
        self.f = np.empty(6)
        self.install(wear)
        displace(self.d, pose)
        mj.mj_step(self.m, self.d, nstep=160 - SUB)
        self.packet = marker_sample(self.d)
        self.pending = self.packet
        mj.mj_step(self.m, self.d, nstep=SUB)
        self.observe()

    def install(self, depth):
        self.wear = depth
        self.fit = worn(self.selected, depth)
        m = self.m = make(
            self.kind, self.params, self.variant, self.fault, self.fit, self.hz, depth
        )
        self.d = initialize(m)
        self.names, self.allowed = pairs(m)
        self.has_keepers = "keeper0" in self.names
        self.rim = m.geom("rim").id
        self.hinge = m.joint("flip").dofadr[0]
        self.meter = WearMeter(m) if self.accumulate else None

    def age_block(self):
        """Change solids at rest only. Keep the entire integration state, including the filter memory."""
        if self.mode != "closed" or self.load[8] or self.meter is None:
            raise ValueError("wear update under load")
        self.total += self.meter.integral
        mask = mj.mjtState.mjSTATE_INTEGRATION
        saved = np.empty(mj.mj_stateSize(self.m, mask))
        mj.mj_getState(self.m, self.d, saved, mask)
        self.install(self.total * AGE["mm_per_Nmm"])
        mj.mj_setState(self.m, self.d, saved, mask)
        mj.mj_forward(self.m, self.d)

    def observe(self):
        bad = super().observe()
        if self.meter and self.load[8]:
            self.meter.step(self.m, self.d)
        return bad

    def preflight(self):
        marks = None if self.channel == "blind" else self.packet
        age = 5 if self.channel == "late" else REF["age_ms"]
        self.pose = estimate(marks, age)
        self.reference = dict(markers=marks, age_ms=age, pose=self.pose)
        if not accept(self.pose):
            return "datum"
        # Off-line gauging, rounded to the nearest micrometre.
        if round(self.wear, 3) >= AGE["reject_mm"]:
            return "wear"
        return "ok"

    def plan(self, op, fault):
        p = Stroke(self.d.ctrl * 1000, self.pose)
        if op in ("place", "return"):
            if op == "place":
                cartridge(p, True)
            transfer(
                p,
                self.kind,
                op == "place",
                self.params["offset"] if op == "place" else (0, 0),
                fault,
            )
            if op == "return":
                cartridge(p, False)
            p.move("home", PARK[:3], 5)
            return p
        flip(p, self.kind, op == "open", fault, radius(self.variant))
        return Monitored(self, p)

    def frame(self, n, pickup):
        if n:
            # The plate only moves in the fixture challenge. Reuse its digitized
            # stationary reading, but advance the one-sample delay on every step.
            self.packet = self.pending
            if self.slip:
                self.pending = marker_sample(self.d)
        return [
            *super().frame(n, pickup),
            *self.d.ctrl[1:].tolist(),
            *self.d.act.tolist(),
            *self.d.actuator_force[1:].tolist(),
            *self.d.mocap_pos[0].tolist(),
            self.d.mocap_quat[0, 3],
        ]

    def run(self, op, fault="", frames=None):
        why = self.preflight()
        if why != "ok":
            raise PermissionError(why)
        self.guard = None
        yield from super().run(op, fault, frames)
        self.last.update(
            reference=self.reference,
            guard=self.guard,
            wear_mm=self.wear,
            pole_hz=self.hz,
            fit=asdict(self.fit),
            slip_Nmm=self.total + (self.meter.integral if self.meter else 0),
        )
