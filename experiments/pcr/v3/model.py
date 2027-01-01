"""Millimetre drawing frame, Z up, X parallel to the hinge. MuJoCo receives SI."""

from pathlib import Path
import json
from functools import lru_cache
from math import sin, cos, pi
from xml.etree.ElementTree import Element, SubElement as sub, tostring
import mujoco as mj
from ..v2.model import SPEC as PREVIOUS, DT
from ..v1.ledger import ROOT

HERE = Path(__file__).resolve().parent
SOURCE = ROOT / "library/assemblies/pcr-v3.json"
SPEC = json.loads(SOURCE.read_text())
HEAD = SPEC["head"]
DOCK = SPEC["dock"]
LIMIT = SPEC["limits"]
Y = DOCK["y"]
HANDLE = DOCK["handle"]
TRAVEL = DOCK["stroke"]
OFFSET = HEAD["nose_x"]
HEIGHT = HEAD["nose_z"]
R = HEAD["nose_radius"]
PARK = (-45, Y, 24, 5)
SUB = 8
STEP = DT / SUB


def vec(v, f=1):
    return " ".join(f"{i*f:.12g}" for i in v)


def mm(*v):
    return vec(v, 0.001)


def setup(name):
    root = Element("mujoco", model=name)
    sub(root, "compiler", angle="degree", inertiafromgeom="false", autolimits="true")
    sub(
        root,
        "option",
        timestep=str(STEP),
        integrator="implicitfast",
        cone="elliptic",
        impratio="50",
        iterations="45",
        tolerance="1e-10",
    )
    default = sub(root, "default")
    sub(
        default,
        "geom",
        solref=".00055 1",
        solimp=".97 .997 .0001",
        friction=".34 .00002 .00001",
        condim="3",
    )
    return root, sub(root, "worldbody"), sub(root, "actuator"), sub(root, "equality")


def shape(parent, name, pos, half, kind="box", **extra):
    return sub(
        parent, "geom", type=kind, name=name, pos=mm(*pos), size=mm(*half), **extra
    )


def body(parent, name, pos, mass, inertia, center=(0, 0, 0), **extra):
    b = sub(parent, "body", pos=mm(*pos), name=name, **extra)
    sub(
        b,
        "inertial",
        pos=mm(*center),
        mass=str(mass),
        diaginertia=vec([mass * (x * 0.001) ** 2 for x in inertia]),
    )
    return b


def slide(b, name, axis, lo, hi, ref=0, **attrs):
    return sub(
        b,
        "joint",
        name=name,
        type="slide",
        axis=vec(axis),
        range=mm(lo, hi),
        ref=mm(ref),
        solreflimit=".0006 1",
        **attrs,
    )


def drive(a, name, k, d, force):
    sub(
        a,
        "position",
        joint=name,
        name=name,
        kp=str(k),
        kv=str(d),
        forcerange=vec((-force, force)),
        inheritrange="1",
    )


def head(world, a, eq, at):
    """One wrist, two mirrored jaws, a fixed projection. No independent probe motion."""
    x, y, z, gap = at
    b = body(world, "head", (x, y, z), 0.032, (12, 12, 12), gravcomp="1")
    for i, n in enumerate("xyz"):
        slide(b, n, [int(j == i) for j in range(3)], -165, 180, at[i])
        drive(a, n, 28000, 48, HEAD["wrist_stop"])
    shape(b, "palm", (0, 0, 24), (19, 6, 4))
    shape(b, "stem", (HEAD["stem_x"], 0, 19.5), (2, 2, 8.5))
    # A fixed round-edged rib. Its central section is cylindrical, not a rolling joint.
    xmin, xmax = HEAD["stem_x"], HEAD["nose_end"]
    shape(
        b,
        "beak",
        ((xmin + xmax) * 0.5, 0, HEIGHT),
        (R, (xmax - xmin) * 0.5),
        "capsule",
        euler="0 90 0",
        priority="2",
        friction=".095 .00001 .00001",
    )
    for side, k in (("L", -1), ("R", 1)):
        j = body(b, "jaw" + side, (k * gap, 0, 0), 0.003, (6, 6, 2), gravcomp="1")
        slide(j, "jaw" + side, (k, 0, 0), *HEAD["jaw_half_range"], gap)
        w = HEAD["finger_thickness"]
        a0 = HEAD["toe_in"]
        d = HEAD["width_y"] / 2
        h = HEAD["toe_thickness"]
        shape(
            j,
            "pad" + side,
            (k * w / 2, 0, 10),
            (w / 2, d, 10),
            friction="1.05 .00008 .00001",
            priority="1",
            condim="4",
        )
        shape(
            j,
            "toe" + side,
            (k * (w - a0) / 2, 0, -h / 2),
            ((w + a0) / 2, d, h / 2),
            friction=".68 .00004 .00001",
        )
    sub(
        eq,
        "joint",
        joint1="jawL",
        joint2="jawR",
        polycoef="0 1 0 0 0",
        solref=".0005 1",
        solimp=".998 .999 .0001",
    )
    drive(a, "jawL", 3500, 8, 5.8)


def dims(kind):
    spec = PREVIOUS["inserts"][kind]
    s = spec["scale"]
    return s, spec["diameter"] * 0.5, spec["length"]


def rack_sites(kind, slot, tight=False):
    rack = SPEC["rack"][kind]
    dx, dy = rack[tight or "pitch"]
    for row in range(rack["rows"]):
        for col in range(rack["columns"]):
            if (row, col) != slot:
                yield row, col, (col - slot[1]) * dx, (row - slot[0]) * dy


def seat(parent, prefix, y, s):
    # Four small support lands leave the X approach channels free.
    for i, (u, v) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))):
        shape(
            parent,
            prefix + str(i),
            (u * 6.42 * s, y + v * 3.68 * s, -6.2 * s),
            (0.75 * s, 0.98 * s, 2 * s),
        )
    for i, u in enumerate((-1, 1)):
        shape(
            parent,
            prefix + "Guide" + str(i),
            (0, y + u * 6.55 * s, -8 * s),
            (7.25 * s, 0.75 * s, 2.7 * s),
        )


def rack(world, kind, slot, tight):
    s, r, length = dims(kind)
    for row, col, x, y in rack_sites(kind, slot, tight):
        n = f"neighbor_{row}_{col}_"
        shape(world, n + "wall", (x, y, -length / 2), (r, length / 2 - s), "cylinder")
        shape(world, n + "rim", (x, y, -3.35 * s), (7.2 * s, 5.2 * s, 0.85 * s))
        shape(world, n + "lid", (x, y, 0), (6.5 * s, s), "cylinder")
        shape(world, n + "tab", (x, y + 8 * s, 0), (2.5 * s, 1.7 * s, s))
    seat(world, "rack", 0, s)


def sleeve(world, s, blocked):
    c = body(world, "sleeve", (TRAVEL, Y, 0), 0.023, (10, 12, 13))
    slide(
        c,
        "rail",
        (1, 0, 0),
        0,
        TRAVEL,
        TRAVEL,
        frictionloss=".12",
        damping=".24",
        solreffriction=".0006 1",
    )
    seat(c, "socket", 0, s)
    for k, sign in enumerate((-1, 1)):
        shape(
            c, "runner" + str(k), (0, sign * 6.55 * s, -10 * s), (10, 0.75 * s, 1 * s)
        )
        shape(
            world,
            "guide" + str(k),
            (11, Y + sign * 6.95 * s, -12.2 * s),
            (23, 1 * s, 1 * s),
        )
    shape(c, "spine", (12.5, 0, -10 * s), (3, 7 * s, 1.0 * s))
    shape(c, "gripArm", (20, 0, -10 * s), (5, 2, 1.1 * s))
    shape(c, "stalk", (HANDLE, 0, -5 * s), (1.5, 1.5, 5 * s))
    shape(c, "handle", (HANDLE, 0, 2), (3, 2, 2))
    if blocked:
        shape(world, "railStop", (19, Y, -10 * s), (1, 2, 1 * s))


def insert(root, world, kind, xy):
    s, r, length = dims(kind)
    spec = PREVIOUS["inserts"][kind]
    tube = body(
        world,
        "tube",
        (*xy, 0.018),
        spec["body_g"] / 1000,
        (11 * s, 11 * s, 4 * s),
        (0, 0, -0.42 * length),
    )
    sub(tube, "freejoint", name="tube")
    shape(tube, "rim", (0, 0, -3.35 * s), (7.2 * s, 5.2 * s, 0.85 * s))
    cut = -s - length + spec["taper"]
    shape(tube, "wall", (0, 0, (cut - s) / 2), (r, (-cut - s) / 2), "cylinder")
    pts = [
        (rad * cos(j * pi / 12), rad * sin(j * pi / 12), z)
        for rad, z in ((r, cut), (0.38 * r, cut - spec["taper"]))
        for j in range(24)
    ]
    sub(
        sub(root, "asset"), "mesh", name="cone", vertex=mm(*(v for p in pts for v in p))
    )
    sub(tube, "geom", name="cone", type="mesh", mesh="cone")
    shape(tube, "lip", (0, 0.63 * r, -1.38 * s), (0.63 * r, 0.85 * s, 0.38 * s))
    pivot = 6.5 * s
    lid = body(
        tube,
        "lid",
        (0, -pivot, 0),
        spec["lid_g"] / 1000,
        (3.6 * s, 3.6 * s, 4.9 * s),
        (0, pivot, 0),
    )
    sub(
        lid,
        "joint",
        name="flip",
        type="hinge",
        axis="1 0 0",
        range="-2 112",
        solreflimit=".00065 1",
        damping=str(0.00014 * s**2),
        armature=str(1.5e-7 * s**2),
    )
    shape(lid, "cap", (0, pivot, 0), (6.5 * s, s), "cylinder")
    shape(lid, "tab", (0, pivot + 8 * s, 0), (2.5 * s, 1.7 * s, s))
    contact = sub(root, "contact")
    for k, sign in enumerate((-1, 1)):
        n = "bead" + str(k)
        shape(
            lid,
            n,
            (sign * 0.45 * r, pivot + 0.63 * r, -0.65 * s),
            (0.35 * s,),
            "sphere",
        )
        sub(
            contact,
            "pair",
            geom1=n,
            geom2="lip",
            solref=".00055 1",
            solimp=".99 .999 .0001",
        )
    # Low-energy passive over-centre spring, independent of the first snap load.
    sub(
        tube, "site", name="base", pos=mm(0, -pivot - 2.24 * s, -3.32 * s), size=".0001"
    )
    sub(lid, "site", name="eye", pos=mm(0, 4 * s, 0), size=".0001")
    t = sub(
        sub(root, "tendon"), "spatial", name="spring", springlength="0", stiffness="90"
    )
    for k in ("base", "eye"):
        sub(t, "site", site=k)


@lru_cache(maxsize=20)
def cell_model(kind, slot, xy, tight=None, blocked=False):
    s, _, _ = dims(kind)
    root, world, a, eq = setup("Dry cassette")
    rack(world, kind, slot, tight)
    sleeve(world, s, blocked)
    insert(root, world, kind, xy)
    # Ideal indexed hold-down after independent seating. The wrist is never constrained to the tube.
    sub(
        eq,
        "weld",
        name="hold",
        body1="tube",
        body2="sleeve",
        relpose="0 0 0 1 0 0 0",
        active="false",
        solref=".0006 1",
        solimp=".999 .9999 .0001",
        torquescale=".02",
    )
    pin = body(world, "pin", (0, Y + 9.1 * s, -8 * s), 0.003, (1, 1, 1), gravcomp="1")
    slide(pin, "pin", (0, 0, 1), -9 * s, 0.7 * s, -8 * s)
    drive(a, "pin", 9000, 10, 4)
    shape(pin, "blocker", (0, 0, 0), (0.5 * s, 1.9 * s), "capsule")
    head(world, a, eq, PARK)
    return mj.MjModel.from_xml_string(tostring(root, encoding="unicode"))
