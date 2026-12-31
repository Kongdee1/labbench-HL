"""Trusted, simulation-only v1 fixtures. Nothing in this module goes to the controller."""

from xml.etree import ElementTree as ET
import math

import mujoco as mj
import numpy as np

from labbench.api import Action
from labbench.scene import ROOT, vec
from labbench.sim import Workcell

GROUPS = {"grip": ("normal", "edge", "outage"), "dock": ("near", "offset", "wide")}
LIMITS = {"grip": (600, 2), "dock": (1500, 25)}


class Fixture(Workcell):
    def __init__(self, seed, group):
        super().__init__(rgb=False)
        self.seed = seed
        self.group = group
        self.rng = np.random.default_rng([seed, 100])
        self.fault = ""
        self.peak = 0.0
        self.tries = self.streak = self.steps = 0
        self.crossed = self.seated = self.raised = False
        self.photos = []
        self.cue = None
        self.retry = self.blocked = False
        self.attempt_peak = self.first_peak = 0.0
        self.best = -float("inf")
        self.errors = None
        self.trace = []
        self.setup()

    def fail(self, reason):
        self.fault = self.fault or reason

    def photo(self):
        if self.kind != "grip" or len(self.photos) >= 2:
            raise ValueError("No further capture available")
        x, y, z, *_ = self.observe().joints_m
        if max(abs(x), abs(y), abs(z - 0.1)) > 0.002:
            raise ValueError("Return home before requesting RGB")
        if self.group == "outage" and not self.photos:
            frame = None
        else:
            frame = self.render()
        self.photos.append(frame)
        return frame

    def _after_substep(self):
        d = self._data
        force = abs(d.actuator_force[2])
        self.peak = max(self.peak, float(force))
        if d.warning.number.any():
            self.fail("simulation_warning")
        self.monitor(d)

    def apply(self, a):
        self.before(a)
        obs = self.step(a)
        self.steps += 1
        depth, error, good, flags = self.measure(obs)
        self.best = max(self.best, depth)
        self.streak = self.streak + 1 if good else 0
        if self.streak >= 11 and not self.seated:
            self.seated = True
            self.errors = error
        self.trace.append(
            [
                self.steps,
                a.x,
                a.y,
                a.z,
                a.gap,
                *obs.joints_m,
                *obs.forces_n,
                depth,
                error,
                int(good),
                self.tries,
                flags,
            ]
        )
        if self.tries > LIMITS[self.kind][1]:
            self.fail("attempt_limit")
        return obs

    def result(self):
        ok = self.finished() and not self.fault and self.tries > 0
        return dict(
            seed=self.seed,
            group=self.group,
            success=int(ok),
            reason=self.fault or ("ok" if ok else "incomplete"),
            attempts=self.tries,
            steps=self.steps,
            seconds=round(0.02 * self.steps, 3),
            retry=int(self.retry),
            blocked=int(self.blocked),
            peak_z_n=round(self.peak, 5),
            best_mm=round(self.best * 1000, 4),
            error_at_hold=self.errors,
            first_peak_mm=round(self.first_peak * 1000, 4),
            **self.details,
        )


class Grip(Fixture):
    kind = "grip"

    def setup(self):
        self.reset(seed=self.seed)
        m = self._model
        cam = m.camera("overview")
        cam.pos[:] = (-0.13, -0.075, 0.28)
        cam.pos[:2] += self.rng.uniform(-0.001, 0.001, 2)
        cam.quat[:] = [1, 0, 0, 0]
        cam.fovy[0] = 47
        self.target = m.geom("vial_shell").id
        self.pads = {m.geom(n).id for n in ("left_pad", "right_pad")}
        self.robot = self.pads | {m.geom("palm").id}
        self.forbidden = {m.geom(n).id for n in ("table", "block_shell")}
        self.table = m.geom("table").id
        self.base = None
        for _ in range(20):
            self.step(Action())
        self.steps = 20
        x, y, self.base = self._data.body("vial").xpos.copy()
        low, high = {"normal": (0, 6), "edge": (14, 21), "outage": (37, 43)}[self.group]
        dx, dy = (
            self.rng.uniform(-2, 2),
            self.rng.choice([-1, 1]) * self.rng.uniform(low, high),
        )
        self.cue = (float(x + dx / 1000), float(y + dy / 1000))
        self.details = dict(dx_mm=dx, dy_mm=dy)
        self.closed = False

    def monitor(self, d):
        for c in d.contact:
            i, j = c.geom
            if (i in self.robot and j in self.forbidden) or (
                j in self.robot and i in self.forbidden
            ):
                self.fail("forbidden_contact")
            if self.target in (i, j) and self.table in (i, j) and self.raised:
                self.fail("drop")
        if self.base is not None and d.body("vial").xpos[2] - self.base > 0.01:
            self.raised = True

    def before(self, a):
        if a.gap < 0.03 and not self.closed:
            self.tries += 1
            self.closed = True
            if self.tries > 1:
                self.retry = True
        if a.gap > 0.05:
            self.closed = False

    def measure(self, obs):
        d = self._data
        obj = d.body("vial")
        rise = float(obj.xpos[2] - self.base)
        tilt = math.degrees(math.acos(np.clip(obj.xmat[8], -1, 1)))
        touched = {int(g) for c in d.contact if self.target in c.geom for g in c.geom}
        supported = self.pads <= touched and self.table not in touched
        if self.tries == 1:
            self.first_peak = max(self.first_peak, rise)
        return rise, tilt, supported and rise >= 0.05 and tilt <= 10, int(supported)

    def finished(self):
        return self.streak >= 11


def dock_model(x, y):
    xml = ET.fromstring(ROOT.joinpath("workcell.xml").read_text())
    tool = xml.find(".//body[@name='tool']")
    ET.SubElement(
        tool,
        "geom",
        name="pin",
        size=".005 .005 .030",
        pos="0 0 .030",
        material="orange",
        mass=".035",
    )
    jig = ET.SubElement(
        xml.find("worldbody"), "body", name="socket", pos=vec(x, y, 0.017)
    )
    for sign in (-1, 1):
        ET.SubElement(
            jig,
            "geom",
            name=f"side_x{sign}",
            pos=vec(sign * 0.014, 0, 0),
            size=".008 .022 .017",
            material="teal",
        )
        ET.SubElement(
            jig,
            "geom",
            name=f"side_y{sign}",
            pos=vec(0, sign * 0.014, 0),
            size=".006 .008 .017",
            material="teal",
        )
    return mj.MjModel.from_xml_string(ET.tostring(xml, encoding="unicode"))


class Dock(Fixture):
    kind = "dock"

    def setup(self):
        span = {"near": 0.5, "offset": 2.25, "wide": 3.8}[self.group]
        self.x, self.y = self.rng.uniform(-span, span, 2) / 1000
        self.details = dict(dx_mm=self.x * 1000, dy_mm=self.y * 1000)
        self._model = m = dock_model(self.x, self.y)
        self._data = mj.MjData(m)
        self.restart()
        self.pin = m.geom("pin").id
        self.table = m.geom("table").id
        self.walls = {m.geom(f"side_{a}{s}").id for a in "xy" for s in (-1, 1)}
        self.in_contact = self.probing = False
        self.prev = Action()

    def monitor(self, d):
        if self.peak > 15:
            self.fail("force_limit")
        self.in_contact = False
        for c in d.contact:
            pair = set(c.geom)
            if pair & self.walls:
                if self.pin not in pair:
                    self.fail("jaw_collision")
                else:
                    self.in_contact = True
                    self.blocked = True
                    if self.lateral:
                        self.fail("loaded_translation")
            if pair == {self.table, self.pin}:
                self.fail("pin_table")

    def before(self, a):
        self.lateral = (a.x, a.y) != (self.prev.x, self.prev.y)
        if self.lateral and self.in_contact:
            self.fail("loaded_translation")
        if a.z < 0.034 and not self.probing:
            self.probing = True
            self.tries += 1
            if self.tries > 1:
                self.retry = True
        if a.z >= 0.035:
            self.probing = False
        self.prev = a

    def measure(self, obs):
        x, y, z, *_ = obs.joints_m
        depth = 0.034 - z
        err = max(abs(x - self.x), abs(y - self.y)) * 1000
        if self.tries == 1:
            self.first_peak = max(self.first_peak, depth)
        return depth, float(err), depth >= 0.020 and err <= 1, int(self.in_contact)

    def finished(self):
        return (
            self.seated and self.observe().joints_m[2] >= 0.044 and not self.in_contact
        )
