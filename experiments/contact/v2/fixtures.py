"""Versioned contact fixtures. Ground truth is never returned to the worker."""

from collections import deque
from dataclasses import dataclass, replace
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from labbench.api import Action
from labbench.scene import ROOT, vec
from ..cells import Grip, Dock

GROUPS = {
    "grip": ("normal", "edge", "outage", "blind", "blackout"),
    "dock": ("reference", "angle", "fit", "sensor", "combined", "square", "stress"),
}


class GripV2(Grip):
    def setup(self):
        label = self.group
        if label in ("blind", "blackout"):
            self.group = "edge"
        super().setup()
        self.group = label
        self.gain = float(np.random.default_rng([self.seed, 201]).uniform(0.8, 1.15))
        self.details["gain"] = self.gain
        self.last_frame = -100
        self.last_action = Action()

    def photo(self):
        denied = (
            self.group == "blackout"
            or (not self.photos and self.group in ("blind", "outage"))
            or self.steps - self.last_frame < 16
        )
        self.last_frame = self.steps
        if denied:
            x, y, z, *_ = self.observe().joints_m
            if len(self.photos) >= 2 or max(abs(x), abs(y), abs(z - 0.1)) > 0.002:
                raise ValueError("Invalid camera request")
            self.photos.append(None)
            return None
        frame = super().photo()
        self.photos[-1] = np.clip(frame.astype(np.float32) * self.gain, 0, 255).astype(
            np.uint8
        )
        return self.photos[-1]

    def apply(self, action):
        self.last_action = action
        return super().apply(action)

    def proof(self):
        if self.raised and not self.fault:
            for _ in range(40):
                if self.steps >= 600 or self.fault:
                    break
                self.apply(self.last_action)

    def finished(self):
        return self.streak >= 51


@dataclass(frozen=True)
class Assembly:
    """Physical dimensions in mm, extrinsic XYZ rotations in degrees."""

    x: float
    y: float
    roll: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0
    pin_x: float = 10.0
    pin_y: float = 10.0
    hole_x: float = 12.0
    hole_y: float = 12.0
    tip_x: float = 0.0
    tip_y: float = 0.0
    length: float = 60.0
    rim: float = 34.0
    friction: float = 0.9
    chamfer: float = 0.8
    noise: int = 0
    delay: int = 0

    @classmethod
    def sample(cls, seed, group):
        rng = np.random.default_rng([seed, 100])
        x, y = rng.uniform(-3.8, 3.8, 2)
        level = 2 if group == "stress" else 1
        all_on = group in ("combined", "square", "stress")
        angle = level if all_on or group == "angle" else 0
        fit = level if all_on or group == "fit" else 0
        noise = level if all_on or group == "sensor" else 0

        def delta(bound):
            return rng.uniform(-bound, bound)

        return cls(
            x,
            y,
            delta(0.6) * angle,
            delta(0.6) * angle,
            delta(3) * angle,
            10 + delta(0.05) * fit,
            10 + delta(0.05) * fit,
            12 + delta(0.08) * fit,
            12 + delta(0.08) * fit,
            delta(0.08) * fit,
            delta(0.08) * fit,
            60 + delta(0.1) * fit,
            34 + delta(0.1) * fit,
            rng.uniform(0.45, 1.1) if fit else 0.9,
            0.0 if group == "square" else 0.8,
            noise,
            2 if noise == 2 else int(rng.integers(2)) if noise else 0,
        )

    def corners(self):
        # Profile rings in the moving tool frame. Tip face, bevel shoulder, mount.
        rings = []
        for z, b in (
            (60 - self.length, self.chamfer),
            (60 - self.length + self.chamfer, 0),
            (60, 0),
        ):
            rings.append(
                [
                    (
                        self.tip_x + i * (self.pin_x / 2 - b),
                        self.tip_y + j * (self.pin_y / 2 - b),
                        z,
                    )
                    for i, j in [(-1, -1), (-1, 1), (1, 1), (1, -1)]
                ]
            )
        return np.array(rings) * 0.001


def build(a):
    xml = ET.fromstring(ROOT.joinpath("workcell.xml").read_text())
    tool = xml.find(".//body[@name='tool']")
    pin = ET.SubElement(
        tool,
        "geom",
        name="pin",
        mass=".035",
        material="orange",
        friction=vec(a.friction, 0.005, 0.0001),
    )
    if a.chamfer:
        ET.SubElement(
            xml.find("asset"), "mesh", name="bevel", vertex=vec(*a.corners().ravel())
        )
        pin.attrib.update(type="mesh", mesh="bevel")
    else:
        pin.attrib.update(
            size=vec(a.pin_x / 2000, a.pin_y / 2000, a.length / 2000),
            pos=vec(a.tip_x / 1000, a.tip_y / 1000, 0.06 - a.length / 2000),
        )
    quat = np.empty(4)
    mj.mju_euler2Quat(quat, np.deg2rad([a.roll, a.pitch, a.yaw]), "XYZ")
    jig = ET.SubElement(
        xml.find("worldbody"),
        "body",
        name="socket",
        pos=vec(a.x / 1000, a.y / 1000, a.rim / 1000),
        quat=vec(*quat),
    )
    hx, hy = a.hole_x / 2000, a.hole_y / 2000
    for sign in (-1, 1):
        for axis, (cx, cy, w, h) in {
            "x": (sign * (hx + 0.008), 0, 0.008, hy + 0.016),
            "y": (0, sign * (hy + 0.008), hx, 0.008),
        }.items():
            ET.SubElement(
                jig,
                "geom",
                name=f"side_{axis}{sign}",
                material="teal",
                pos=vec(cx, cy, -0.017),
                size=vec(w, h, 0.017),
                friction=vec(a.friction, 0.005, 0.0001),
            )
    return mj.MjModel.from_xml_string(ET.tostring(xml, encoding="unicode"))


class Feedback:
    """Fixed calibration bias per assembly plus quantized delayed readout."""

    def __init__(self, seed, a, initial):
        self.rng = np.random.default_rng([seed, 202])
        self.level = a.noise
        self.bias = (
            self.rng.uniform(-1, 1, 10) * np.repeat([0.00002, 0.05], 5) * a.noise
        )
        self.sigma = np.repeat([0.000015, 0.04], 5) * a.noise
        self.quantum = np.repeat([0.00001, 0.0625], 5)
        self.history = deque([initial] * a.delay)

    def __call__(self, obs):
        if not self.level:
            return obs
        self.history.append(obs)
        delayed = self.history.popleft()
        x = delayed.joints_m + delayed.forces_n
        samples = (
            np.rint(
                (x + self.bias + self.rng.standard_normal(10) * self.sigma)
                / self.quantum
            )
            * self.quantum
        )
        return replace(obs, joints_m=tuple(samples[:5]), forces_n=tuple(samples[5:]))


class DockV2(Dock):
    def setup(self):
        a = self.assembly = Assembly.sample(self.seed, self.group)
        self.details = vars(a).copy()
        self._model = m = build(a)
        self._data = mj.MjData(m)
        initial = self.restart()
        self.feedback = Feedback(self.seed, a, initial)
        self.pin = m.geom("pin").id
        self.table = m.geom("table").id
        self.walls = {m.geom(f"side_{axis}{s}").id for axis in "xy" for s in (-1, 1)}
        self.in_contact = self.probing = False
        self.prev = Action()
        self.rotation = self._data.body("socket").xmat.reshape(3, 3).copy()
        self.origin = self._data.body("socket").xpos.copy()
        self.half = np.array([a.hole_x, a.hole_y]) / 2000
        self.rings = a.corners() @ self.rotation
        self.lowest = self.min_clearance = 0.0

    def before(self, a):
        previous = self.tries
        super().before(a)
        if self.tries != previous:
            self.seated = False
            self.streak = 0
            self.errors = None

    def apply(self, a):
        true_obs = super().apply(a)
        return self.feedback(true_obs)

    def geometry(self, xyz):
        # Intersect all four straight edges with the actual tilted entrance
        # plane. Convexity makes the ring endpoints sufficient for containment.
        tip, shoulder, _ = self.rings + (np.asarray(xyz) - self.origin) @ self.rotation
        axis = self.rotation[2]
        mouth = shoulder - shoulder[:, 2:3] * axis / axis[2]
        clearance = self.half - np.maximum.reduce(
            [np.abs(r[:, :2]).max(axis=0) for r in (mouth, shoulder, tip)]
        )
        error = np.max(np.abs(tip[:, :2].mean(axis=0)))
        return (
            -float(tip[:, 2].max()),
            float(error),
            float(clearance.min()),
            float(tip[:, 2].min()),
        )

    def measure(self, obs):
        depth, err, margin, self.lowest = self.geometry(obs.joints_m[:3])
        self.min_clearance = margin
        if self.tries == 1:
            self.first_peak = max(self.first_peak, depth)
        return (
            depth,
            err * 1000,
            depth >= 0.020 and err <= 0.001 and margin >= 0,
            int(self.in_contact),
        )

    def finished(self):
        return self.seated and self.lowest >= 0.010 and not self.in_contact


def fixture(task, seed, group):
    if group not in GROUPS[task]:
        raise ValueError(group)
    return (GripV2 if task == "grip" else DockV2)(seed, group)
