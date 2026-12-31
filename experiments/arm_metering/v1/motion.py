"""Map V5 work coordinates to the six-axis flange. Millimetres and radians."""

from functools import lru_cache
import math
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from experiments.arm_reach.v1 import kinematics as k
from experiments.arm_tasks.v1 import rig
from experiments.t03_water.v5 import verify

OFFSET = np.array([-150.0, 490.0, 0.0])
LENGTH = 356.0
LIMIT = np.radians(k.SPEC["joint_limit_abs_deg"])
SPEED = np.radians(k.SPEC["joint_speed_max_deg_s"])


class Invalid(Exception):
    pass


@lru_cache(maxsize=30000)
def solve(xyz):
    # Use the elbow-up, downward wrist branch throughout, without wraps.
    tip = OFFSET + xyz + [0, 0, LENGTH - k.LENGTH]
    for q in k.inverse(tip, k.DOWN):
        if q[0] < 0 and q[2] > 0 and q[4] < 0:
            return q
    raise Invalid("unreachable")


@lru_cache(maxsize=512)
def path(start, end, seconds):
    n = max(1, math.ceil(math.dist(start, end) / 2))
    knots = np.array([solve(tuple(p)) for p in np.linspace(start, end, n + 1)])
    if np.any(abs(knots) > LIMIT) or np.max(abs(np.diff(knots, axis=0))) > np.radians(
        k.D["max_sample_joint_delta_deg"]
    ):
        raise Invalid("joint")
    # Each straight Cartesian move uses the V5 quintic time law.
    ratio = float(np.max(abs(np.diff(knots, axis=0)) * n * 1.875 / seconds / SPEED))
    if ratio > 1:
        raise Invalid("speed")
    count = max(1, math.ceil(seconds * 100))
    u = np.linspace(0, 1, count + 1)
    f = u**3 * (10 - 15 * u + 6 * u * u)
    refs = np.column_stack([np.interp(f, np.linspace(0, 1, n + 1), v) for v in knots.T])
    return refs, OFFSET + np.array(start) + np.outer(f, np.subtract(end, start)), ratio


def model(layout, case, phase):
    # Reuse V5 fixed obstacles and geometry for each mounted tool/disposable state.
    original = ET.fromstring(verify.xml(layout, case, *phase))
    xml = ET.Element("mujoco")
    ET.SubElement(xml, "compiler", angle="radian")
    world = ET.SubElement(xml, "worldbody")
    for g in original.findall("worldbody/geom"):
        g.set("pos", rig.vec(np.fromstring(g.get("pos"), sep=" ") + OFFSET / 1000))
        world.append(g)
    rig.robot(xml, world, "change")
    flange = world.find(".//body[@name='flange']")
    datum = ET.SubElement(
        flange, "body", name="outlet", pos=rig.mm([0, 0, LENGTH]), quat="0 1 0 0"
    )
    for g in original.findall(".//body[@name='quill']/geom"):
        datum.append(g)
    m = mj.MjModel.from_xml_string(ET.tostring(xml, encoding="unicode"))
    return m, mj.MjData(m)


class Station:
    def __init__(self, layout):
        self.layout = layout
        self.models = {}
        self.checks = {}

    def state(self, case, phase):
        key = case["tube"], case["slot"], tuple(phase)
        if key not in self.models:
            self.models[key] = model(self.layout, case, phase)
        return self.models[key]

    def segment(self, case, a, b, seconds, phase):
        key = (case["tube"], case["slot"], tuple(a), tuple(b), seconds, tuple(phase))
        if key in self.checks:
            return self.checks[key]
        m, d = self.state(case, phase)
        if a == b:
            refs, targets, ratio = [solve(tuple(a))], [OFFSET + a], 0.0
        else:
            refs, targets, ratio = path(tuple(a), tuple(b), seconds)
        error = tilt = 0.0
        outlet = d.body("outlet")
        for q, p in zip(refs, targets):
            d.qpos[:] = q
            mj.mj_forward(m, d)
            if d.ncon:
                pair = d.contact.geom[0]
                raise Invalid(
                    "contact:" + ",".join(m.geom(i).name or str(i) for i in pair)
                )
            if d.warning.number.any() or not np.isfinite(outlet.xpos).all():
                raise Invalid("solver")
            error = max(error, float(np.linalg.norm(outlet.xpos * 1000 - p)))
            tilt = max(tilt, math.degrees(math.acos(np.clip(outlet.xmat[8], -1, 1))))
        if error > 0.05 or tilt > 0.1:
            raise Invalid("pose")
        result = len(refs), error, tilt, ratio
        self.checks[key] = result
        return result

    def check(self, case):
        first = case["events"][0]
        pos, phase, t = first["xyz"], first["phase"], 0.0
        count = 0
        error = tilt = speed = 0.0
        for e in case["events"]:
            try:
                duration = round(e["t"] - t, 10)
                if duration <= 0 or (
                    pos != e["xyz"] and (e["kind"] != "move" or phase != e["phase"])
                ):
                    raise Invalid("discontinuous")
                n, dx, angle, ratio = self.segment(
                    case, pos, e["xyz"], duration, e["phase"]
                )
            except Invalid as exc:
                return dict(
                    ok=False,
                    reason=str(exc),
                    event=e["label"],
                    pos=e["xyz"],
                    frames=count,
                )
            count += n
            error = max(error, dx)
            tilt = max(tilt, angle)
            speed = max(speed, ratio)
            pos, phase, t = e["xyz"], e["phase"], e["t"]
        return dict(
            ok=True, frames=count, peak_mm=error, peak_deg=tilt, speed_fraction=speed
        )
