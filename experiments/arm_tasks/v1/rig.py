"""MuJoCo contact fixtures. mm inputs, SI XML. Only the six arm joints are prescribed."""

from xml.etree import ElementTree as ET
import math
import numpy as np
import mujoco as mj
from experiments.arm_reach.v1.kinematics import LINKS, TOOL, LENGTH, BENCH
from .policy import stations


def vec(v):
    return " ".join(str(float(x)) for x in v)


def mm(v):
    return vec(np.asarray(v) / 1000)


def box(parent, name, pos, size, mass=0, **attrs):
    return ET.SubElement(
        parent,
        "geom",
        name=name,
        type="box",
        pos=mm(pos),
        size=mm(np.array(size) / 2),
        mass=str(mass),
        **attrs,
    )


def robot(xml, world, task):
    root = world
    for i, (a, d, alpha) in enumerate(LINKS):
        body = ET.SubElement(root, "body", name=f"link{i}")
        ET.SubElement(
            body, "joint", name=f"q{i}", type="hinge", axis="0 0 1", armature="100"
        )
        # Reduced shells between consecutive DH origins. The mounting plane is not a collision surface.
        r = [0.075, 0.052, 0.044, 0.043, 0.040, 0.035][i]
        ET.SubElement(
            body,
            "geom",
            type="cylinder" if i == 5 else "capsule",
            fromto=mm([0, 0, 0, a, 0, d]),
            size=str(r),
            name=f"arm{i}",
            mass="1",
        )
        root = ET.SubElement(
            body,
            "body",
            pos=mm([a, 0, d]),
            euler=vec([alpha, 0, 0]),
            name="flange" if i == 5 else f"frame{i}",
        )
    box(root, "adapter", (0, 0, 10), (90, 48, 20), 0.125)
    if task == "change":
        return
    box(
        root,
        "palm",
        (0, 0, LENGTH - TOOL["length_mm"] - 35),
        TOOL["size_mm"],
        TOOL["mass_g"] / 1000,
    )
    actuators = ET.SubElement(xml, "actuator")
    thick, width = BENCH["tools"]["flat"]["section_mm"]
    for name, s in (("left", -1), ("right", 1)):
        finger = ET.SubElement(root, "body", name=name)
        ET.SubElement(
            finger,
            "joint",
            name=name,
            type="slide",
            axis=f"{s} 0 0",
            range=".003 .046",
            damping="1",
        )
        box(
            finger,
            name,
            (s * thick / 2, 0, LENGTH - TOOL["length_mm"] / 2),
            (thick, width, TOOL["length_mm"]),
            0.045,
            priority="2",
            friction=".85 .001 .0001",
            condim="4",
        )
        ET.SubElement(
            actuators,
            "position",
            joint=name,
            kp="2600",
            kv="19",
            ctrlrange=".003 .046",
            forcerange="-6 6",
        )


def variation(seed):
    if seed == 0:
        return 1.0, 0.85, 0.0, 1.0
    u = np.random.default_rng(seed).uniform
    return u(0.85, 1.15), u(0.65, 1.0), u(-0.6, 0.6), u(0.85, 1.15)


def build(task, seed, dt):
    scale, mu, dx, drag = variation(seed)
    xml = ET.Element("mujoco")
    ET.SubElement(xml, "compiler", angle="radian", autolimits="true")
    ET.SubElement(
        xml,
        "option",
        timestep=str(dt),
        integrator="implicitfast",
        cone="elliptic",
        impratio="100",
        gravity="0 0 -9.81",
    )
    default = ET.SubElement(xml, "default")
    ET.SubElement(default, "geom", solref=".003 1", solimp=".96 .995 .0005")
    world = ET.SubElement(xml, "worldbody")
    robot(xml, world, task)
    for name in ("left", "right"):
        pad = xml.find(f".//geom[@name='{name}']")
        if pad is not None:
            pad.set("friction", f"{mu} .001 .0001")
    places = stations(task)
    x, y, z = places[0]
    if task in ("cross", "side", "rack", "invert"):
        h = 20 if task == "cross" else 32
        for i, (u, v, w) in enumerate(places):
            box(world, f"seat{i}", (u, v, w - h / 2 - 8), (175, 120, 16))
        if task == "cross":
            box(world, "tower", (-400, 600, 130), (200, 200, 260))
        if task in ("side", "rack"):
            for s in (-1, 1):
                box(world, f"post{s}", (s * 100, 850, 300), (20, 160, 600))
            box(world, "roof", (0, 850, places[-1][2] + 158), (220, 160, 16))
        item = ET.SubElement(world, "body", name="item", pos=mm((x + dx, y, z)))
        ET.SubElement(item, "freejoint")
        box(item, "target", (0, 0, 0), (35, 50, h), 0.05 * scale)
    elif task == "change":
        eq = ET.SubElement(xml, "equality")
        for i, (u, v, w) in enumerate(places):
            # Hold each parked module by both ends of its palm. Fingers hang freely.
            for side in (-1, 1):
                box(world, f"stand{i}_{side}", (u + side * 48, v, w - 45), (12, 64, 80))
            module = ET.SubElement(
                world, "body", name=f"module{i}", pos=mm((u + dx, v, w))
            )
            ET.SubElement(module, "freejoint")
            box(
                module,
                f"head{i}",
                (0, 0, 30),
                TOOL["size_mm"],
                TOOL["mass_g"] * 0.001 * scale,
            )
            for side in (-1, 1):
                # Interchangeable parked heads, jaws fixed open, no powered fingers in this fixture.
                if i == 0:
                    box(
                        module,
                        f"flat{side}",
                        (side * 32.5, 0, -35),
                        (7, 20, 60),
                        0.045 * scale,
                    )
                else:
                    box(
                        module,
                        f"stem{side}",
                        (side * 37, 0, -35),
                        (6, 16, 60),
                        0.039 * scale,
                    )
                    box(
                        module,
                        f"pad{side}",
                        (side * 31.5, 0, -61.5),
                        (5, 16, 7),
                        0.006 * scale,
                    )
            ET.SubElement(
                eq,
                "weld",
                body1="flange",
                body2=f"module{i}",
                active="false",
                relpose="0 0 .085 0 1 0 0",
                solref=".004 1",
            )
    else:
        pivot = dict(
            drawer=(x, y, z), door=(x - 210, y, z), screw=(x, y, z), lid=(x, y + 70, z)
        )[task]
        parent = world
        if task == "screw":
            parent = ET.SubElement(world, "body", name="thread", pos=mm(pivot))
            ET.SubElement(
                parent,
                "joint",
                name="rise",
                type="slide",
                axis="0 0 1",
                damping="2",
                range="0 .0022",
            )
            ET.SubElement(
                parent,
                "inertial",
                mass=".01",
                pos="0 0 0",
                diaginertia=".00001 .00001 .00001",
            )
            ET.SubElement(
                ET.SubElement(xml, "equality"),
                "joint",
                joint1="travel",
                joint2="rise",
                polycoef=vec([0, 2 * math.pi / 0.006, 0, 0, 0]),
                solimp=".9999 .9999 .0001",
                solref=".003 1",
            )
            pivot = (0, 0, 0)
        body = ET.SubElement(parent, "body", name="item", pos=mm(pivot))
        axis = dict(drawer="0 -1 0", door="0 0 -1", screw="0 0 1", lid="-1 0 0")[task]
        slide = task == "drawer"
        maximum = (
            0.14 if slide else math.radians(dict(door=65, screw=125, lid=105)[task])
        )
        ET.SubElement(
            body,
            "joint",
            name="travel",
            type="slide" if slide else "hinge",
            axis=axis,
            range=f"0 {maximum}",
            frictionloss=str((0.4 if slide else 0.003) * drag),
            damping=str(dict(drawer=2, door=0.04, screw=0.003, lid=0.008)[task] * drag),
        )
        target = dict(
            drawer=(0, 0, 0), door=(210, 0, 0), screw=(0, 0, 0), lid=(0, -70, 0)
        )[task]
        box(
            body,
            "target",
            target,
            (35, 35, 28) if task == "screw" else (35, 24, 32),
            0.035 * scale,
        )
        if task == "door":
            box(body, "panel", (105, 58, 0), (240, 14, 170), 0.22 * scale)
        if task == "drawer":
            box(body, "panel", (0, 70, 0), (240, 20, 105), 0.32 * scale)
        if task == "lid":
            box(body, "panel", (0, -18, 0), (68, 36, 8), 0.02 * scale)
        if task == "screw":
            box(world, "holder", (0, 650, 52), (65, 65, 104))
    return mj.MjModel.from_xml_string(ET.tostring(xml, encoding="unicode"))
