"""Compile a seeded development scene. Free bodies get initial poses only here."""

import tomllib
from importlib.resources import files
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from .task import T01

ROOT = files("labbench")
DISTRIBUTION = tomllib.loads(ROOT.joinpath("development.toml").read_text())


def vec(*values: float) -> str:
    return " ".join(map(str, values))


def build(seed: int) -> mj.MjModel:
    rng = np.random.default_rng(seed)
    root = ET.fromstring(ROOT.joinpath("workcell.xml").read_text())
    world = root.find("worldbody")

    def sample(key: str) -> float:
        return rng.uniform(*DISTRIBUTION[key])

    for name, (x, y, z) in T01.destinations:
        vial = name == "vial"
        color = "orange" if vial else "teal"
        rack = ET.SubElement(world, "body", name=f"{name}_slot", pos=vec(x, y, z))
        ET.SubElement(
            rack,
            "geom",
            name=f"{name}_floor",
            size=".052 .052 .003",
            pos="0 0 -.003",
            material=color,
        )
        for sign in (-1, 1):
            ET.SubElement(
                rack, "geom", size=".003 .052 .009", pos=vec(sign * 0.049, 0, 0.009)
            )
            ET.SubElement(
                rack, "geom", size=".046 .003 .009", pos=vec(0, sign * 0.049, 0.009)
            )

        w, h = sample("half_width_m"), sample("height_m") / 2
        pos = vec(
            sample("x_m"), np.sign(y) * sample("abs_y_m"), h + DISTRIBUTION["drop_m"]
        )
        obj = ET.SubElement(
            world, "body", name=name, pos=pos, euler=vec(0, 0, sample("yaw_rad"))
        )
        ET.SubElement(obj, "freejoint", name=f"{name}_free")
        shape = "cylinder" if vial else "box"
        ET.SubElement(
            obj,
            "geom",
            name=f"{name}_shell",
            type=shape,
            material=color,
            size=vec(w, h) if vial else vec(w, w, h),
            mass=str(sample("mass_kg")),
            friction=vec(sample("friction"), 0.004, 0.0001),
        )
        ET.SubElement(
            obj,
            "geom",
            {"class": "trim"},
            type=shape,
            material="white",
            size=vec(w + 0.0002, 0.005) if vial else vec(w + 0.0002, w + 0.0002, 0.005),
        )
    return mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))
