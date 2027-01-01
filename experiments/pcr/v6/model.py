"""Existing four working axes. An externally displaced base and two passive datums."""

import json
import math
from pathlib import Path
from dataclasses import replace
import numpy as np
import mujoco as mj
from ..v3 import model as base
from ..v5 import model as old

HERE = Path(__file__).resolve().parent
SOURCE = base.ROOT / "library/assemblies/pcr-v6.json"
CFG = json.loads(SOURCE.read_text())
DRIVE = CFG["drive"]
AGE = CFG["aging"]
REF = CFG["reference"]
ZERO = (0, 0, 0, 0)
AXES = CFG["driven_axes"]


def select(kind, raw):
    """Map a normalized production draw to the v5 selected bin, not an in-place adjustment."""
    if not raw.accepted():
        raise ValueError("raw fit")
    if kind != "pcr200":
        return raw
    half = old.SPEC["bounds_mm"]["channel"]
    lo, hi = CFG["selected_channel_mm"]
    return replace(raw, channel=round(lo + (raw.channel / half + 1) * (hi - lo) / 2, 7))


def worn(fit, depth):
    if not 0 <= depth <= 0.1:
        raise ValueError("wear depth")
    return replace(
        fit,
        radius=fit.radius - depth,
        channel=fit.channel + depth * AGE["channel_ratio"],
        roof=fit.roof + depth * AGE["roof_ratio"],
    )


def filters(actuators, hz):
    if not math.isfinite(hz) or hz <= 0:
        raise ValueError("drive pole")
    for name in AXES:
        actuators.find(f"position[@name='{name}']").set(
            "timeconst", str(1 / (2 * math.pi * hz))
        )


def initialize(m):
    d = mj.MjData(m)
    d.ctrl[:] = d.qpos[m.jnt_qposadr[m.actuator_trnid[:, 0]]]
    if m.na != len(AXES):
        raise ValueError("axis count")
    for name in AXES:
        i = m.actuator(name).id
        d.act[m.actuator_actadr[i]] = d.ctrl[i]
    return d


def make(kind, params, variant, fault, fit, hz, wear):
    s = base.dims(kind)[0]
    root, world, a, eq = base.setup("Dry v6")
    base.rack(
        world, kind, params["slot"], fault if fault in ("narrow", "tight") else None
    )
    # A movable test boundary, never a commanded joint. Local origin is the seat centre.
    mount = base.sub(
        world, "body", name="datum", mocap="true", pos=base.mm(0, base.Y, 0)
    )
    old.cassette(mount, s, fault == "jam", fault == "unlocked", fit)
    for item in list(mount):
        x, y, z = map(float, item.get("pos").split())
        item.set("pos", base.vec((x, y - base.Y * 0.001, z)))
    # MuJoCo suppresses parent-child pairs outside the world. Place the slide
    # on a sibling of the fixed rails and obstruction. Both frames receive
    # exactly the same boundary displacement. No added controls or DOFs.
    carriage = base.sub(
        world, "body", name="carriage_base", mocap="true", pos=base.mm(0, base.Y, 0)
    )
    slide = mount.find("body[@name='sleeve']")
    mount.remove(slide)
    carriage.append(slide)
    for sign, name in [(-1, "left"), (1, "right")]:
        base.sub(
            mount,
            "site",
            name=name,
            pos=base.mm(sign * REF["spacing"] / 2, 0, -12),
            size="0.0005",
        )
    base.insert(root, world, kind, params["xy"])
    for g in world.iter("geom"):
        if g.get("name", "").endswith("rim"):
            g.set(
                "size",
                base.mm(7.2 * s, old.LOCK["shoulder_y"] * s + fit.shoulder, 0.85 * s),
            )
    pin = base.body(
        world, "pin", (0, base.Y + 9.1 * s, -8 * s), 0.003, (1, 1, 1), gravcomp="1"
    )
    base.slide(pin, "pin", (0, 0, 1), -9 * s, 0.7 * s, -8 * s)
    base.drive(a, "pin", 9000, 10, 4)
    base.shape(pin, "blocker", (0, 0, 0), (0.5 * s, 1.9 * s), "capsule")
    old.head(world, a, eq, base.PARK, variant, fit)
    tip = world.find(".//geom[@name='beak']")
    fr = list(map(float, tip.get("friction").split()))
    fr[0] *= 1 - wear * AGE["friction_loss_per_mm"]
    tip.set("friction", base.vec(fr))
    filters(a, hz)
    return mj.MjModel.from_xml_string(base.tostring(root, encoding="unicode"))


def displace(d, pose):
    x, y, z, yaw = pose
    a = math.radians(yaw) * 0.5
    d.mocap_pos[:] = [x / 1000, (base.Y + y) / 1000, z / 1000]
    d.mocap_quat[:] = [math.cos(a), 0, 0, math.sin(a)]


def marker_sample(d):
    """Simulated calibrated marker readout. Only these quantized coordinates go to the guard."""
    step = REF["resolution"]
    return [
        np.round(
            np.rint((d.site(name).xpos * 1000 - [0, base.Y, -12]) / step) * step, 6
        ).tolist()
        for name in ("left", "right")
    ]


def estimate(points, age_ms):
    if points is None or not 0 <= age_ms <= REF["max_ms"]:
        return None
    a, b = np.asarray(points, float)
    if (
        not np.isfinite([a, b]).all()
        or abs(np.linalg.norm(b - a) - REF["spacing"]) > 0.02
        or abs(b[2] - a[2]) > 0.01
    ):
        return None
    return [
        *np.round((a + b) / 2, 6).tolist(),
        round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), 6),
    ]


def accept(pose):
    return pose is not None and all(
        abs(x) <= REF[k] for x, k in zip(pose, ("xy", "xy", "z", "yaw"), strict=True)
    )


class WearMeter:
    """Sum normal force times tangential relative travel at the tip, N mm."""

    def __init__(self, m):
        self.tip = m.geom("beak").id
        self.force = np.zeros(6)
        self.jac = np.empty((2, 3, m.nv))
        self.integral = 0.0

    def step(self, m, d):
        for i, c in enumerate(d.contact):
            if self.tip not in c.geom:
                continue
            mj.mj_contactForce(m, d, i, self.force)
            for j, g in enumerate(c.geom):
                mj.mj_jac(m, d, self.jac[j], None, c.pos, m.geom_bodyid[g])
            dv = (self.jac[0] - self.jac[1]) @ d.qvel
            tangent = c.frame.reshape(3, 3)[1:] @ dv
            self.integral += float(
                self.force[0] * np.linalg.norm(tangent) * m.opt.timestep * 1000
            )
