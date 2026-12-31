"""Dry handling fixtures. Millimetres and grams here, SI at the MuJoCo boundary."""

from dataclasses import dataclass
from pathlib import Path
import tomllib
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np
from labbench.scene import ROOT, vec

HERE = Path(__file__).parent
SPEC = tomllib.loads((HERE / "parts.toml").read_text())
PARTS = SPEC["parts"]
G, W, D, A = (SPEC[k] for k in ("gripper", "wrist", "design", "gantry"))
BASE = 6.0
SOURCE, TARGET = -95.0, 95.0


@dataclass(frozen=True)
class Variation:
    dx: float = 0
    dy: float = 0
    dz: float = 0
    yaw: float = 0
    mass_scale: float = 1
    pad_mu: float = 0.8
    rack_mu: float = 0.35
    clearance_delta: float = 0
    gain: float = 1
    roll: float = 0
    pitch: float = 0
    size_fraction: float = 0
    target_x: float = 0
    target_y: float = 0


def variation(seed):
    if seed == 0:
        return Variation()
    u = np.random.default_rng(seed).uniform
    e = A["repeatability"]
    return Variation(
        *map(
            float,
            [
                *u(-e, e, 3),
                u(-0.45, 0.45),
                u(0.7, 1.3),
                u(0.35, 1.1),
                u(0.2, 0.55),
                u(-0.2, 0.2),
                u(0.8, 1.2),
                *u(-0.25, 0.25, 2),
                u(-1, 1),
                *u(-0.4, 0.4, 2),
            ],
        )
    )


def mm(*v):
    return vec(*(np.asarray(v) / 1000))


def geom(body, name, pos, size, color, mass=0, kind="box", **extra):
    props = dict(type=kind, name=name, pos=mm(*pos), rgba=color, mass=str(mass / 1000))
    if size:
        props["size"] = mm(*size)
    return ET.SubElement(body, "geom", props | extra)


NAVY = ".12 .20 .28 1"
METAL = ".62 .71 .78 1"
IVORY = ".89 .92 .95 1"
TEAL = ".07 .52 .52 1"
BLUE = ".10 .34 .67 1"
AMBER = ".95 .50 .12 1"
VISUAL = dict(contype="0", conaffinity="0", group="2")


def profile(name):
    return PARTS[name] | PARTS[name]["estimate"]


def machine(xml, world, v):
    # Command coordinates refer to the inner bottom edge of the two fingertips.
    base = world
    actuators = ET.SubElement(xml, "actuator")
    h = D["finger_length"]
    z0 = h + G["size"][2]
    axes = [
        ("x", "1 0 0", 32000, 600, 100),
        ("y", "0 1 0", 35000, 900, 140),
        ("z", "0 0 1", 45000, 615, 85),
    ]
    for i, (name, axis, k, b, limit) in enumerate(axes):
        travel = A["travel"][i]
        span = mm(-travel / 2, travel / 2) if i < 2 else mm(0, travel)
        base = ET.SubElement(base, "body", name=name + "_slide")
        ET.SubElement(
            base, "joint", name=name, type="slide", axis=axis, range=span, damping="0"
        )
        # Lumped slide inertias. Axis housings are not a detailed gantry CAD model.
        ET.SubElement(
            base,
            "inertial",
            mass=str(D["axis_mass"][i] / 1000),
            pos="0 0 0",
            diaginertia=".03 .03 .03",
        )
        ET.SubElement(
            actuators,
            "position",
            name=name,
            joint=name,
            kp=str(k * v.gain),
            kv=str(b),
            ctrlrange=span,
            forcerange=vec(-limit, limit),
        )
    geom(base, "ram", (0, 0, z0 + W["height"] + 55), (18, 18, 45), METAL)
    geom(base, "adapter", (0, 0, z0 + W["height"] + 5), (28, 28, 5), NAVY)
    # Explicit base inertia overrides the mass of its geoms. Mount and sensor
    # live in a fixed child, immediately above the moving load.
    flange = ET.SubElement(base, "body", name="flange")
    geom(
        flange,
        "mount",
        (0, 0, z0 + W["height"] + 5),
        (27, 27, 5),
        NAVY,
        D["mount_mass"],
        **VISUAL,
    )
    geom(
        flange,
        "mini45",
        (0, 0, z0 + W["height"] / 2),
        (W["diameter"] / 2, W["height"] / 2),
        METAL,
        W["mass"],
        "cylinder",
    )
    tool = ET.SubElement(flange, "body", name="tool")
    ET.SubElement(
        tool, "site", name="load", pos=mm(0, 0, z0), size=".001", rgba="0 0 0 0"
    )
    sensors = ET.SubElement(xml, "sensor")
    for typ in ["force", "torque"]:
        ET.SubElement(sensors, typ, site="load", name="wrist_" + typ)
    w, length, t = G["size"]
    geom(tool, "palm", (0, 0, h + t / 2), (w / 2, length / 2, t / 2), IVORY, G["mass"])
    geom(tool, "label", (0, -length / 2 - 0.1, h + 12), (w / 2, 0.2, 6), TEAL, **VISUAL)
    for side, sign in (("left", -1), ("right", 1)):
        finger = ET.SubElement(tool, "body", name=side)
        span = mm(0, G["stroke"] / 2)
        ET.SubElement(
            finger,
            "joint",
            name=side,
            type="slide",
            axis=vec(sign, 0, 0),
            range=span,
            damping="0",
        )
        m = D["finger_mass"]
        ph = D["pad_height"]
        geom(
            finger,
            side + "_stem",
            (sign * 8, 0, h / 2),
            (3, D["pad_width"] / 2, h / 2),
            NAVY,
            m - 6,
        )
        geom(
            finger,
            side + "_pad",
            (sign * 2.5, 0, ph / 2),
            (2.5, D["pad_width"] / 2, ph / 2),
            AMBER,
            6,
            priority="2",
            solimp=".999 .9999 .00005",
            friction=vec(v.pad_mu, 0.0003, 0.00001),
            condim="4",
        )
        limit = D["max_force_per_drive"]
        ET.SubElement(
            actuators,
            "position",
            name=side,
            joint=side,
            kp="3200",
            kv="23",
            ctrlrange=span,
            forcerange=vec(-limit, limit),
        )
    ET.SubElement(
        ET.SubElement(xml, "equality"),
        "joint",
        joint1="left",
        joint2="right",
        solref=".003 1",
    )


def tube_profile(p):
    r = p["diameter"] / 2
    t = p["taper"]
    end = p["tip"] / 2
    if "tab_span" not in p:
        return [(0, end), (t, r)]
    if p["body"] == 40:
        return [(0, end), (0.17 * t, 0.55 * r), (0.48 * t, 0.86 * r), (t, r)]
    return [(0, 0.65), (1, 2.1), (2.7, end), (t, r)]


def tube(xml, obj, p, mass):
    h = p["height"] - p["cap_h"]
    prof = tube_profile(p)
    vertices = [
        (r * np.cos(a), r * np.sin(a), z)
        for z, r in prof
        for a in np.arange(48) * np.pi / 24
    ]
    ET.SubElement(
        xml.find("asset"), "mesh", name="bottom", vertex=mm(*np.ravel(vertices))
    )
    geom(obj, "tip", (0, 0, 0), None, IVORY, mass * 0.17, "mesh", mesh="bottom")
    geom(
        obj,
        "barrel",
        (0, 0, (p["taper"] + h) / 2),
        (p["diameter"] / 2, (h - p["taper"]) / 2),
        IVORY,
        mass * 0.60,
        "cylinder",
    )
    geom(
        obj,
        "cap",
        (0, 0, h + p["cap_h"] / 2),
        (p["cap"] / 2, p["cap_h"] / 2),
        BLUE,
        mass * 0.23,
        "cylinder",
    )
    if "tab_span" in p:
        geom(
            obj, "tab", (0, 0, h + p["cap_h"] / 2), (2.5, p["tab_span"] / 2, 1.2), BLUE
        )
    else:
        for i in range(7):
            geom(
                obj,
                f"tick{i}",
                (0, -p["diameter"] / 2, h - 22 - 7 * i),
                (2, 0.09, 0.25),
                BLUE,
                **VISUAL,
            )


def plate(obj, p, mass):
    # Exterior only: wells are visual landmarks, not contacts for probes.
    s = p["skirt_h"]
    h = p["height"]
    geom(
        obj,
        "skirt",
        (0, 0, s / 2),
        (p["width"] / 2, p["length"] / 2, s / 2),
        IVORY,
        mass * 0.24,
    )
    geom(
        obj,
        "plate",
        (0, 0, (s + h) / 2),
        (p["upper_width"] / 2, p["upper_length"] / 2, (h - s) / 2),
        IVORY,
        mass * 0.76,
    )
    nx, ny = p["grid"]
    r = p["opening"] / 2
    for i in range(nx):
        for j in range(ny):
            pos = (
                (i - (nx - 1) / 2) * p["pitch"],
                (j - (ny - 1) / 2) * p["pitch"],
                h + 0.015,
            )
            round_well = p["shape"] == "circle"
            geom(
                obj,
                f"well_{i}_{j}",
                pos,
                (r, 0.015) if round_well else (r, r, 0.015),
                BLUE if (i, j) == (0, 0) else NAVY,
                0,
                "cylinder" if round_well else "box",
                **VISUAL,
            )


def rack(world, p, name, x, v):
    body = ET.SubElement(
        world,
        "body",
        name=name,
        pos=mm(x + v.target_x, v.target_y, BASE),
        euler=vec(*np.deg2rad([v.roll, v.pitch, v.yaw])),
    )
    opts = dict(priority="1", friction=vec(v.rack_mu, 0.0002, 0.00001))
    if "grid" in p:
        geom(body, name + "_floor", (0, 0, -3), (47, 68, 3), TEAL, **opts)
        gap = 1.1 + v.clearance_delta
        for i in (-1, 1):
            for j in (-1, 1):
                geom(
                    body,
                    f"{name}_x{i}_{j}",
                    (i * (p["width"] / 2 + gap + 2), j * 51, 2),
                    (2, 10, 2),
                    TEAL,
                    **opts,
                )
                geom(
                    body,
                    f"{name}_y{i}_{j}",
                    (i * 31, j * (p["length"] / 2 + gap + 2), 2),
                    (10, 2, 2),
                    TEAL,
                    **opts,
                )
    else:
        # Lower seat supports the tapered end. Upper guide constrains tilt.
        z = p["taper"] * 0.68
        radius = np.interp(z, *zip(*tube_profile(p)))
        top = p["taper"] + (4 if "tab_span" in p else 20)
        n = 16
        for k in range(n):
            a = 2 * np.pi * k / n
            for tier, r, lo, hi in (
                ("seat", radius, -BASE, z),
                ("guide", p["diameter"] / 2 + 0.85 + v.clearance_delta, z, top),
            ):
                d = r + 3
                geom(
                    body,
                    f"{name}_{tier}{k}",
                    (d * np.cos(a), d * np.sin(a), (lo + hi) / 2),
                    (3, d * np.tan(np.pi / n), (hi - lo) / 2),
                    TEAL,
                    euler=vec(0, 0, a),
                    **opts,
                )


def make(name, v, step=0.001):
    xml = ET.fromstring(ROOT.joinpath("workcell.xml").read_text())
    xml.remove(xml.find("actuator"))
    xml.find("option").attrib.update(
        timestep=str(step), impratio="10", iterations="80", tolerance="1e-10"
    )
    xml.find("default/geom").attrib.update(solref=".003 1", solimp=".95 .99 .0005")
    world = xml.find("worldbody")
    for b in world.findall("body"):
        world.remove(b)
    machine(xml, world, v)
    p = profile(name)
    rack(world, p, "source", SOURCE, Variation())
    rack(world, p, "target", TARGET, v)
    if "grid" in p:
        for dim in ("width", "length", "upper_width", "upper_length"):
            p[dim] += v.size_fraction * 0.2
    else:
        p["diameter"] += v.size_fraction * 0.08
    obj = ET.SubElement(world, "body", name="item", pos=mm(SOURCE, 0, BASE + 0.35))
    ET.SubElement(obj, "freejoint", name="item_free")
    mass = p["mass"] * v.mass_scale
    if "grid" in p:
        plate(obj, p, mass)
    else:
        tube(xml, obj, p, mass)
    return mj.MjModel.from_xml_string(ET.tostring(xml, encoding="unicode"))
