"""Dry v5 solids. Local dimensions are mm. The solver uses SI and Z up."""

from dataclasses import dataclass
from functools import lru_cache
from math import asin, pi, sqrt
import json
import random
from pathlib import Path
import mujoco as mj
from ..v3 import model as base
from ..v4 import model as old
from ..v4.model import ELASTIC, LOCK, LEVER, flex_mm as flex_mm
from ..v3.model import HEAD, ROOT, PARK, Y, mm, shape, body, drive, slide, tostring

HERE = Path(__file__).resolve().parent
SOURCE = ROOT / "library/assemblies/pcr-v5.json"
SPEC = json.loads(SOURCE.read_text())
MAT = SPEC["material"]
VARIANTS = SPEC["variants"]
SENSOR = SPEC["sensor"]


@dataclass(frozen=True)
class Fit:
    radius: float = 0.0
    roof: float = 0.0
    shoulder: float = 0.0
    channel: float = 0.0
    rail: float = 0.0

    def accepted(self):
        return all(
            abs(getattr(self, key)) <= bound for key, bound in SPEC["bounds_mm"].items()
        )


def fit_for(label, seed=0):
    b = SPEC["bounds_mm"]
    if label == "nominal":
        return Fit()
    if label == "mixed":
        rng = random.Random(f"fit/{seed}")
        return Fit(**{k: round(rng.uniform(-x, x), 6) for k, x in b.items()})
    if label == "wrong":
        return Fit(roof=-0.08)
    sign = {"tight": 1, "loose": -1}[label]
    return Fit(
        sign * b["radius"],
        -sign * b["roof"],
        sign * b["shoulder"],
        -sign * b["channel"],
        sign * b["rail"],
    )


def radius(variant, fit=Fit()):
    return SPEC["radius"][variant] + fit.radius


def stiffness(variant, fit=Fit()):
    """Castigliano bending approximation. N/mm."""
    circle = pi * radius(variant, fit) ** 4 / 4
    square = ELASTIC["back_width"] * ELASTIC["back_height"] ** 3 / 12
    thin = LEVER if variant == "round" else ELASTIC["contact"] - ELASTIC["back_end"]
    return 3 * MAT["modulus_MPa"] / ((LEVER**3 - thin**3) / square + thin**3 / circle)


def mass_kg(variant, fit=Fit()):
    r = radius(variant, fit)
    volume = pi * r * r * (HEAD["nose_end"] - ELASTIC["root"] + 2 * r / 3)
    if variant == "back":
        # Integrate the segment of the round section inside the elevated rib.
        h = ELASTIC["back_height"] / 2 - ELASTIC["back_up"]
        shared = r * r * (pi / 2 + asin(h / r)) + h * sqrt(r * r - h * h)
        volume += (ELASTIC["back_end"] - ELASTIC["root"]) * (
            ELASTIC["back_width"] * ELASTIC["back_height"] - shared
        )
    return volume * MAT["density_g_cm3"] * 1e-6


def head(world, a, eq, at, variant, fit=Fit()):
    old.head(world, a, eq, at, variant)
    b = world.find(".//body[@name='flex']")
    m = mass_kg(variant, fit)
    inertia = b.find("inertial")
    inertia.set("mass", str(m))
    inertia.set("diaginertia", base.vec([m * 1e-6, m * 49e-6, m * 49e-6]))
    k = stiffness(variant, fit) * LEVER**2 / 1000
    for j in b.findall("joint"):
        j.set("stiffness", str(k))
        j.set("damping", str(k * ELASTIC["damping_s"]))
    b.find("geom[@name='beak']").set(
        "size", mm(radius(variant, fit), (HEAD["nose_end"] - HEAD["stem_x"]) / 2)
    )


def cassette(world, s, blocked, missing, fit):
    old.cassette(world, s, blocked, missing)
    c = world.find("body[@name='sleeve']")
    c.set("pos", mm(base.TRAVEL, Y + fit.rail, 0))
    for g in list(c.findall("geom")):
        name = g.get("name")
        pos = [float(x) * 1000 for x in g.get("pos").split()]
        half = [float(x) * 1000 for x in g.get("size").split()]
        if name.startswith("cheek"):
            half[1] -= fit.channel / 2
            pos[1] += (1 if pos[1] > 0 else -1) * fit.channel / 2
            g.set("size", mm(*half))
        elif name.startswith("keeper"):
            pos[2] += fit.roof
        elif name.startswith("socketEnd"):
            # D05, formerly only in STEP. Include the foot in contact.
            u = pos[2] - half[2]
            shape(
                c,
                "foot" + name[-1],
                (*pos[:2], (u - 9 * s) / 2),
                (*half[:2], (u + 9 * s) / 2),
            )
        else:
            continue
        g.set("pos", mm(*pos))


@lru_cache(maxsize=20)
def cell_model(
    kind, slot, xy, variant, tight=None, blocked=False, missing=False, fit=Fit()
):
    s = base.dims(kind)[0]
    root, world, a, eq = base.setup("Dry v5")
    base.rack(world, kind, slot, tight)
    cassette(world, s, blocked, missing, fit)
    base.insert(root, world, kind, xy)
    for g in world.iter("geom"):
        if g.get("name", "").endswith("rim"):
            g.set("size", mm(7.2 * s, LOCK["shoulder_y"] * s + fit.shoulder, 0.85 * s))
    pin = body(world, "pin", (0, Y + 9.1 * s, -8 * s), 0.003, (1, 1, 1), gravcomp="1")
    slide(pin, "pin", (0, 0, 1), -9 * s, 0.7 * s, -8 * s)
    drive(a, "pin", 9000, 10, 4)
    shape(pin, "blocker", (0, 0, 0), (0.5 * s, 1.9 * s), "capsule")
    head(world, a, eq, PARK, variant, fit)
    return mj.MjModel.from_xml_string(tostring(root, encoding="unicode"))
