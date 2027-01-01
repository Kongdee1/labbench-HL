"""Tube in the cold holder: does it stay down when the needle comes out?

The seal grips the needle, so withdrawal drags the tube upward. A 1.5 mL tube weighs about a
gram, which is 0.01 N, while withdrawal drag is of the order of a newton. Weight alone cannot
hold the tube down by two orders of magnitude, so the holder needs a retaining feature or the
station needs a stripper. This model puts a number on what that feature has to take.
"""

from dataclasses import dataclass
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from .spec import Spec
from .seat import mm


@dataclass
class Holder:
    spec: Spec
    retention_n: float = 0.0  # what the holder's detent can hold, N

    def model(self):
        tube = self.spec.part("ep15-septum")["spec"]
        bore = self.spec.get("holder.bore_mm")
        depth = self.spec.get("holder.depth_mm")
        mass = self.spec.get("tube.mass_g") / 1000
        root = ET.fromstring(
            "<mujoco><compiler angle='radian' autolimits='true'/>"
            "<option timestep='.0002' integrator='implicitfast' cone='elliptic'/>"
            "<default><geom type='box' solref='.002 1' friction='.5 .005 .0001'/></default>"
            "<worldbody/></mujoco>"
        )
        world = root.find("worldbody")
        block = ET.SubElement(world, "body", name="holder")
        for sign in (-1, 1):
            for axis in (0, 1):
                pos = [0, 0, depth / 2 - depth]
                pos[axis] = sign * (bore / 2 + 4)
                size = [4, 9, depth / 2]
                if axis == 1:
                    size = [9, 4, depth / 2]
                ET.SubElement(block, "geom", size=mm(*size), pos=mm(*pos))
        ET.SubElement(block, "geom", name="floor", size=mm(9, 9, 2), pos=mm(0, 0, -depth - 2))
        body = ET.SubElement(world, "body", name="tube", pos=mm(0, 0, -depth))
        ET.SubElement(body, "freejoint", name="tube_free")
        ET.SubElement(
            body,
            "geom",
            name="tube",
            type="cylinder",
            size=mm(float(tube["diameter"]) / 2, float(tube["body"]) / 2),
            pos=mm(0, 0, tube["body"] / 2),
            mass=str(mass),
        )
        return mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))

    def withdraw(self, drag_n=None, seconds=0.4):
        """Pull up on the tube with the seal's drag and see how far the tube comes with it."""
        drag_n = self.spec.get("septum.withdraw_drag_n") if drag_n is None else drag_n
        model = self.model()
        data = mj.MjData(model)
        body = mj.mj_name2id(model, mj.mjtObj.mjOBJ_BODY, "tube")
        for _ in range(int(0.2 / model.opt.timestep)):
            mj.mj_step(model, data)
        start = float(data.qpos[2])
        left = False
        for _ in range(int(seconds / model.opt.timestep)):
            data.xfrc_applied[body, 2] = max(0.0, drag_n - self.retention_n)
            mj.mj_step(model, data)
            if (float(data.qpos[2]) - start) * 1000 > 5.0:
                left = True  # out of the bore; how much further it flies means nothing
                break
        lift = (float(data.qpos[2]) - start) * 1000
        return {
            "drag_n": drag_n,
            "retention_n": self.retention_n,
            "lift_mm": round(min(lift, 5.0), 3),
            "left_the_bore": left,
            "stayed": bool(not left and lift < 0.5),
            "weight_n": round(self.spec.get("tube.mass_g") / 1000 * 9.81, 4),
        }

    def needed(self, margin=1.5):
        """What the detent has to take: the drag, with a margin, since weight is negligible."""
        drag = self.spec.get("septum.withdraw_drag_n", pick="high")
        return {
            "drag_high_n": drag,
            "required_n": round(drag * margin, 2),
            "weight_n": round(self.spec.get("tube.mass_g") / 1000 * 9.81, 4),
            "ratio": round(drag / (self.spec.get("tube.mass_g") / 1000 * 9.81)),
        }
