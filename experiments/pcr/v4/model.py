"""Dry v4 assembly. Shared v3 hardware, passive C channels and two-axis elastic bending."""

import json
from pathlib import Path
from functools import lru_cache
from math import pi, hypot, sin
from xml.etree.ElementTree import SubElement as sub, tostring

import mujoco as mj
from ..v3 import model as prev
from ..v3.model import (
    HEAD,
    ROOT,
    R,
    HEIGHT,
    Y,
    PARK,
    dims,
    shape,
    body,
    slide,
    drive,
    setup,
    mm,
)

HERE = Path(__file__).resolve().parent
SOURCE = ROOT / "library/assemblies/pcr-v4.json"
SPEC = json.loads(SOURCE.read_text())
LOCK = SPEC["capture"]
ELASTIC = SPEC["elastic"]
VARIANTS = SPEC["variants"]
LEVER = ELASTIC["contact"] - ELASTIC["root"]


def stiffness(variant):
    """Small-displacement bending. Return equivalent transverse stiffness in N/mm."""
    if variant not in VARIANTS:
        raise ValueError(variant)
    e = ELASTIC["modulus_MPa"]
    circular = pi * R**4 / 4
    b = ELASTIC["back_width"] * ELASTIC["back_height"] ** 3 / 12
    thin = LEVER if variant == "round" else ELASTIC["contact"] - ELASTIC["back_end"]
    return 3 * e / ((LEVER**3 - thin**3) / b + thin**3 / circular)


def flex_mm(q):
    return LEVER * hypot(sin(q[-1]), sin(q[-2]))


def head(world, a, eq, at, variant):
    prev.head(world, a, eq, at)
    palm = world.find("body[@name='head']")
    nose = palm.find("geom[@name='beak']")
    palm.remove(nose)
    root = ELASTIC["root"]
    flex = body(
        palm, "flex", (root, 0, HEIGHT), ELASTIC["mass_kg"], (1, 7, 7), (4, 0, 0)
    )
    k = stiffness(variant) * LEVER**2 / 1000
    for name, axis in (("bend", "0 1 0"), ("side", "0 0 1")):
        sub(
            flex,
            "joint",
            name=name,
            axis=axis,
            type="hinge",
            stiffness=str(k),
            damping=str(k * ELASTIC["damping_s"]),
        )
    nose.set("pos", mm((HEAD["stem_x"] + HEAD["nose_end"]) * 0.5 - root, 0, 0))
    flex.append(nose)
    if variant == "back":
        h = (ELASTIC["back_end"] - root) / 2
        shape(
            flex,
            "back_rib",
            (h, 0, ELASTIC["back_up"]),
            (h, ELASTIC["back_width"] / 2, ELASTIC["back_height"] / 2),
        )


def cassette(world, s, blocked, missing):
    prev.sleeve(world, s, blocked)
    c = world.find("body[@name='sleeve']")
    for g in list(c.findall("geom")):
        if g.get("name").startswith("socket"):
            c.remove(g)
    inner, outer = LOCK["lip_in"], LOCK["lip_out"]
    channel = LOCK["channel"]
    height = LOCK["roof_height"] * s
    z = -2.5 * s + LOCK["play"]
    for i, sg in enumerate((-1, 1)):
        yc = sg * (outer + inner) * s / 2
        half = LOCK["rail_half"] * s
        for j, sign in enumerate((-1, 1)):
            shape(
                c,
                "socket" + str(i * 2 + j),
                (sign * half * 0.5, yc, -6.6 * s),
                (half * 0.5, (outer - inner) * s / 2, 2.4 * s),
            )
        shape(
            c,
            "cheek" + str(i),
            (0, sg * (channel + outer) * s / 2, -5.5 * s),
            (half, (outer - channel) * s / 2, 3.5 * s),
        )
        shape(
            c,
            "socketEnd" + str(i),
            ((7.2 * s + 0.24 + 0.42 * s), yc, -3.5 * s),
            (0.42 * s, (outer - inner) * s / 2, 1.5 * s),
        )
        if not missing:
            window = 3.25 * s
            for k, sign in enumerate((-1, 1)):
                shape(
                    c,
                    "keeper" + str(i * 2 + k),
                    (sign * (half + window) / 2, yc, z + height * 0.5),
                    ((half - window) / 2, (outer - inner) * s / 2, height * 0.5),
                )


@lru_cache(maxsize=24)
def cell_model(kind, slot, xy, variant, tight=None, blocked=False, missing=False):
    s = dims(kind)[0]
    root, world, a, eq = setup("Dry captured slide")
    prev.rack(world, kind, slot, tight)
    cassette(world, s, blocked, missing)
    prev.insert(root, world, kind, xy)
    for g in world.iter("geom"):
        if g.get("name", "").endswith("rim"):
            g.set("size", mm(7.2 * s, LOCK["shoulder_y"] * s, 0.85 * s))
    pin = body(world, "pin", (0, Y + 9.1 * s, -8 * s), 0.003, (1, 1, 1), gravcomp="1")
    slide(pin, "pin", (0, 0, 1), -9 * s, 0.7 * s, -8 * s)
    drive(a, "pin", 9000, 10, 4)
    shape(pin, "blocker", (0, 0, 0), (0.5 * s, 1.9 * s), "capsule")
    head(world, a, eq, PARK, variant)
    return mj.MjModel.from_xml_string(tostring(root, encoding="unicode"))
