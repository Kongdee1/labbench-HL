"""A free empty tube, indexed socket, opposed fingers and a passive over-centre flip top.
Drawing coordinates in mm. +Z up, +Y towards the lid tab. MuJoCo uses SI.
"""

from functools import lru_cache
from math import sin, cos, radians, pi
from xml.etree.ElementTree import Element, SubElement, tostring
import json
from pathlib import Path
import mujoco as mj
from ..v1.ledger import ROOT
from ...mobile_order.v4.model import DT

HERE = Path(__file__).resolve().parent
SOURCE = ROOT / "library/assemblies/pcr-v2.json"
SPEC = json.loads(SOURCE.read_text())
TRAVEL = SPEC["travel"]
LIMIT = SPEC["limits"]
FROM = TRAVEL["from"]
TO = TRAVEL["to"]
SUB = 4
STEP = DT / SUB


def vec(values, scale=1):
    return " ".join(f"{v*scale:.12g}" for v in values)


def mm(*args):
    return vec(args, 0.001)


def dimensions(kind):
    insert = SPEC["inserts"][kind]
    s = insert["scale"]
    return insert, {k: v * s for k, v in SPEC["tool_at_scale_1"].items()}


@lru_cache(maxsize=16)
def build(kind, friction=0.95):
    item, t = dimensions(kind)
    s = item["scale"]
    r = item["diameter"] / 2
    c = t["shoulder_z"]
    a, b, h = (t["shoulder_" + k] / 2 for k in ("width", "depth", "height"))
    lip = t["pivot"]
    m = Element("mujoco", model="Dry tube " + kind)
    SubElement(m, "compiler", angle="degree", inertiafromgeom="false")
    SubElement(
        m,
        "option",
        timestep=str(STEP),
        integrator="implicitfast",
        cone="elliptic",
        impratio="20",
        iterations="30",
        tolerance="1e-11",
        gravity="0 0 -9.81",
    )
    default = SubElement(m, "default")
    SubElement(
        default,
        "geom",
        solref=".0012 1",
        solimp=".96 .995 .0002",
        friction=".42 .00003 .00001",
        condim="3",
    )
    asset = SubElement(m, "asset")
    world = SubElement(m, "worldbody")
    contact = SubElement(m, "contact")
    drives = SubElement(m, "actuator")

    def shape(p, name, xyz, size, form="box", **more):
        return SubElement(
            p, "geom", name=name, pos=mm(*xyz), size=mm(*size), type=form, **more
        )

    def mass(p, kg, xyz, rg):
        SubElement(
            p,
            "inertial",
            mass=str(kg),
            pos=mm(*xyz),
            diaginertia=vec((kg * (v * 0.001) ** 2 for v in rg)),
        )

    def drive(p, name, axis, bounds, ref, kp, kv, f):
        SubElement(
            p,
            "joint",
            name=name,
            axis=vec(axis),
            type="slide",
            range=mm(*bounds),
            ref=mm(ref),
        )
        SubElement(
            drives,
            "position",
            name=name,
            joint=name,
            kp=str(kp),
            kv=str(kv),
            ctrlrange=mm(*bounds),
            forcerange=vec((-f, f)),
        )

    def gantry(name, home, kg, kp, kv, f):
        p = SubElement(world, "body", name=name, pos=mm(*home), gravcomp="1")
        mass(p, kg, (0, 0, 0), (2, 2, 2))
        for i, ax in enumerate("xyz"):
            drive(
                p,
                name + ax,
                [float(j == i) for j in range(3)],
                (-52, 58),
                home[i],
                kp,
                kv,
                f,
            )
        return p

    for seat, (x, y) in zip(("source", "target"), (FROM, TO)):
        for side, sign in (("L", -1), ("R", 1)):
            gap = r + t["guide_clearance"]
            # Through hole. Rails support the integral shoulder and leave the cone free.
            shape(
                world,
                seat + side,
                (x + sign * (gap + 1.65 * s), y, c - h - 3 * s),
                (1.65 * s, 9 * s, 3 * s),
            )
            shape(
                world,
                seat + "Wall" + side,
                (x, y + sign * (gap + 1.2 * s), c - h - 3 * s),
                (gap, 1.2 * s, 3 * s),
            )
            shape(
                world,
                seat + "Stop" + side,
                (x, y + sign * (b + 0.68 * s), c),
                (a, 0.43 * s, h),
            )
    for i, sign in enumerate((-1, 1)):
        shape(
            world,
            "adjacent" + str(i),
            (TO[0], TO[1] + sign * t["keepout_pitch"], -7 * s),
            (lip, 8.5 * s),
            "cylinder",
        )
    tube = SubElement(world, "body", name="tube", pos=mm(*FROM, 0.025))
    SubElement(tube, "freejoint", name="tube")
    mass(
        tube,
        item["body_g"] / 1000,
        (0, 0, -item["length"] * 0.42),
        (11 * s, 11 * s, 4 * s),
    )
    shape(tube, "collar", (0, 0, c), (a, b, h))
    step = -s - item["length"] + item["taper"]
    shape(tube, "barrel", (0, 0, (step - s) / 2), (r, (-step - s) / 2), "cylinder")
    vertices = [
        (radius * cos(j * pi / 12), radius * sin(j * pi / 12), z)
        for radius, z in ((r, step), (r * 0.38, step - item["taper"]))
        for j in range(24)
    ]
    SubElement(
        asset, "mesh", name="nose", vertex=mm(*(q for point in vertices for q in point))
    )
    SubElement(tube, "geom", type="mesh", mesh="nose", name="taper")
    # The cover bears against a physical lip. Explicit pairs re-enable parent-child contact.
    shape(tube, "lip", (0, r * 0.63, -1.38 * s), (r * 0.63, 0.85 * s, 0.38 * s))
    lid = SubElement(tube, "body", name="lid", pos=mm(0, -lip, 0))
    SubElement(
        lid,
        "joint",
        name="flip",
        type="hinge",
        axis="1 0 0",
        range=f'-3 {LIMIT["hinge_deg"]}',
        damping=str(0.000085 * s**3),
        armature=str(1.2e-7 * s**3),
        solreflimit=".0013 1",
    )
    mass(lid, item["lid_g"] / 1000, (0, lip, 0), (3.6 * s, 3.6 * s, 4.9 * s))
    shape(lid, "cover", (0, lip, 0), (t["cap_radius"], s), "cylinder")
    shape(
        lid,
        "tab",
        (0, lip + (t["tab_tip"] + r) / 2, 0),
        (t["tab_width"] / 2, (t["tab_tip"] - r) / 2, s),
    )
    for end, sign in (("L", -1), ("R", 1)):
        shape(
            lid,
            "bead" + end,
            (sign * r * 0.45, lip + r * 0.63, -0.65 * s),
            (0.35 * s,),
            "sphere",
        )
        SubElement(
            contact,
            "pair",
            geom1="lip",
            geom2="bead" + end,
            solref=".0012 1",
            solimp=".98 .999 .0001",
        )
    # Passive spring across dead centre. No joint target, equality, forced angle or latch bit.
    theta = radians(LIMIT["hinge_deg"] / 2)
    d = t["spring_arm"]
    SubElement(
        tube,
        "site",
        name="base",
        pos=mm(0, -lip - d * cos(theta), -d * sin(theta)),
        size=".0002",
    )
    SubElement(lid, "site", name="eye", pos=mm(0, d, 0), size=".0002")
    tendon = SubElement(m, "tendon")
    link = SubElement(
        tendon,
        "spatial",
        name="snap",
        springlength="0",
        stiffness=str(t["spring_N_m"]),
        width=".00016",
    )
    for name in ("base", "eye"):
        SubElement(link, "site", site=name)

    x, y = TO
    for side, sign in (("L", -1), ("R", 1)):
        keeper = SubElement(
            world,
            "body",
            name="keeper" + side,
            pos=mm(x + sign * 10 * s, y, c),
            gravcomp="1",
        )
        mass(keeper, 0.004, (0, 0, 0), (3, 3, 3))
        drive(
            keeper, "keeper" + side, (sign, 0, 0), (5 * s, 11 * s), 10 * s, 3000, 6, 3
        )
        shape(
            keeper,
            "clamp" + side,
            (0, 0, 0),
            (s, 5 * s, 0.78 * s),
            friction="1.25 .0001 .00001",
            priority="1",
        )
    # A retractable test obstruction under the ear, used only for negative controls.
    pin = SubElement(
        world, "body", name="pin", pos=mm(x, y + 9.1 * s, -8 * s), gravcomp="1"
    )
    mass(pin, 0.003, (0, 0, 0), (1, 1, 1))
    drive(pin, "pin", (0, 0, 1), (-9 * s, 0.8 * s), -8 * s, 5000, 7, 4)
    shape(pin, "shim", (0, 0, 0), (0.5 * s, 1.9 * s), "capsule")
    hand = gantry("hand", (*FROM, TRAVEL["safe_z"]), 0.018, 5600, 21, 8)
    for side, sign in (("L", -1), ("R", 1)):
        jaw = SubElement(
            hand,
            "body",
            name="finger" + side,
            pos=mm(sign * 9, 0, t["finger_z"]),
            gravcomp="1",
        )
        mass(jaw, 0.003, (0, 0, 0), (2, 2, 2))
        drive(jaw, "jaw" + side, (sign, 0, 0), (1.8, 10), 9, 1450, 4.3, 2.6)
        shape(
            jaw,
            "back" + side,
            (sign * 1.77 * s, 0, 0),
            (0.47 * s, t["finger_width"] / 2, t["finger_height"] / 2),
        )
        # Four rounded pads avoid a single line contact on the cylindrical wall.
        for j, (dy, dz) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))):
            shape(
                jaw,
                "pad" + side + str(j),
                (sign * 0.95 * s, dy * 1.02 * s, dz * 0.98 * s),
                (1.04 * s,),
                "sphere",
                priority="1",
                friction=f"{friction} .00008 .00001",
                condim="4",
            )
    probe = gantry("probe", (x + 14 * s, y, 27 * s), 0.004, 2800, 6, 2.9)
    shape(
        probe,
        "roller",
        (0, 0, 0),
        (t["ball"],),
        "sphere",
        friction=".14 .00001 .00001",
        priority="1",
    )
    return mj.MjModel.from_xml_string(tostring(m, encoding="unicode"))
