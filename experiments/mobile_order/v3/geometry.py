"""Build the lane test from MO2 geometry. Keep all folded arm shapes in collision groups."""

import xml.etree.ElementTree as ET
from functools import lru_cache
from ..v2 import scene
from .traffic import HOME, OUTLINE


def numbers(s):
    return list(map(float, s.split()))


def shift(x, y):
    return [a + b for a, b in zip(x, y, strict=True)]


@lru_cache
def equipment():
    template = ET.fromstring(scene.xml("B00000001", [0, 0, 0], 0, "normal")).find(
        "worldbody"
    )
    fixed = []
    for g in template.findall("geom"):
        if g.get("name").startswith("line"):
            continue
        if g.get("name") == "floor":
            g.set("pos", "1.7 -1.45 -.03")
            g.set("size", "3.45 3.0 .03")
        fixed.append(g)
    for dock in template.findall("body"):
        if dock.get("name").startswith("dock"):
            pad = dock.find("geom")
            pad.set(
                "pos",
                scene.vector(shift(numbers(pad.get("pos")), numbers(dock.get("pos")))),
            )
            fixed.append(pad)
    moving = []

    def visit(body, offset):
        for geom in body.findall("geom"):
            geom.attrib.pop("class", None)
            pos = shift(offset, numbers(geom.get("pos")))
            geom.set("pos", scene.vector(pos))
            size = numbers(geom.get("size"))
            for k in (0, 1):
                if (
                    pos[k] - size[k] < OUTLINE[k] - 1e-10
                    or pos[k] + size[k] > OUTLINE[k + 2] + 1e-10
                ):
                    raise ValueError("folded envelope too small")
            moving.append(geom)
        for child in body.findall("body"):
            visit(child, shift(offset, numbers(child.get("pos"))))

    visit(template.find("body[@name='drive']/body[@name='base']"), [0, 0, 0])
    return fixed, moving


def xml():
    fixed, moving = equipment()
    parts = [ET.tostring(g, encoding="unicode") for g in fixed]
    drives = []
    sensors = []
    for i, (x, y) in enumerate(HOME):
        parts.append(
            f'<body name="cart{i}" pos="{x} {y} 0" gravcomp="1"><inertial pos="0 0 .65" mass="32.53" diaginertia="10 10 10"/>'
        )
        for axis, direction, ref, lo, hi, force in (
            ("x", "1 0 0", x, -0.12, 3.52, 180),
            ("y", "0 1 0", y, -3.22, 0.05, 125),
        ):
            key = f"{axis}{i}"
            parts.append(
                f'<joint name="{key}" type="slide" axis="{direction}" ref="{ref}" range="{lo} {hi}"/>'
            )
            drives.append(
                f'<position joint="{key}" kp="40000" kv="2200" ctrlrange="{lo} {hi}" forcerange="{-force} {force}"/>'
            )
            sensors.append(f'<jointpos joint="{key}"/>')
        for g in moving:
            name = g.get("name")
            parts.append(
                ET.tostring(g, encoding="unicode").replace(
                    f'name="{name}"', f'name="{name}{i}"'
                )
            )
        parts.append(
            f'</body><body name="load{i}" pos="{x} {y} .8701"><freejoint/><geom name="load{i}" size=".026 .030 .020" mass=".052"/></body>'
        )
    return f"""<mujoco model="MO3"><compiler autolimits="true"/>
    <option timestep="{scene.DT}" integrator="implicitfast" cone="elliptic" impratio="100"/>
    <default><geom type="box" solref=".005 1" solimp=".98 .995 .001" friction=".85 .001 .00001"/>
    <default class="paint"><geom contype="0" conaffinity="0" mass="0"/></default></default>
    <worldbody>{''.join(parts)}</worldbody>
    <actuator>{''.join(drives)}</actuator><sensor>{''.join(sensors)}</sensor></mujoco>"""
