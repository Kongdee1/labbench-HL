"""Cup on the balance pan: does anything but the cup push on the pan?

The claim the titration cup's modification rests on is that its collar clamps the rim and
carries the electrode and the needle without touching the pan, so the weighing path is cup to
pan and nothing else. A balance that reads 0.1 mg cannot tell a false weight from a real one,
so the check has to be mechanical. Here the pan is a spring with the load cell's stiffness and
the reading is its deflection; the probe is either hung from the frame or let rest on the cup.
"""

from dataclasses import dataclass
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from .spec import Spec
from .seat import mm

G = 9.81
PAN_KG = 0.02  # the pan itself, tared out of the reading


@dataclass
class Pan:
    spec: Spec
    interference_mm: float = 0.0  # how far the collar reaches below the loaded rim

    def model(self):
        cup = self.spec.part("titration-cup")["spec"]["estimate"]
        pan = self.spec.get("balance.pan_mm")
        stiff = self.spec.get("balance.pan_stiffness_n_per_mm") * 1000  # N/m
        cup_kg = self.spec.get("cup.mass_g") / 1000
        fill_kg = self.spec.get("cup.fill_g") / 1000
        probe_kg = self.spec.get("probe.mass_g") / 1000
        gap = self.spec.get("cup.collar_clearance_mm")
        root = ET.fromstring(
            "<mujoco><compiler angle='radian' autolimits='true'/>"
            "<option timestep='.0002' integrator='implicitfast' cone='elliptic'/>"
            "<default><geom type='box' solref='.002 1' friction='.8 .005 .0001'/></default>"
            "<worldbody/></mujoco>"
        )
        world = root.find("worldbody")
        body = ET.SubElement(world, "body", name="pan")
        ET.SubElement(body, "joint", name="weigh", type="slide", axis="0 0 1",
                      stiffness=str(stiff), damping="34", range="-.02 .02")
        ET.SubElement(body, "geom", name="pan", type="cylinder", size=mm(pan / 2, 1.5),
                      pos=mm(0, 0, -1.5), mass=str(PAN_KG))
        vessel = ET.SubElement(world, "body", name="cup", pos=mm(0, 0, 0.2))
        ET.SubElement(vessel, "freejoint", name="cup_free")
        ET.SubElement(vessel, "geom", name="wall", type="cylinder",
                      size=mm(float(cup["od"]) / 2, float(cup["height"]) / 2),
                      pos=mm(0, 0, cup["height"] / 2), mass=str(cup_kg + fill_kg))
        # The collar is held by the frame. With touching=True it sits on the rim instead.
        sink = (cup_kg + fill_kg) * G / (stiff / 1000) if self.interference_mm else 0.0
        bottom = float(cup["height"]) + 0.2 - sink - self.interference_mm
        if not self.interference_mm:
            bottom = float(cup["height"]) + 0.2 + gap
        collar = ET.SubElement(world, "body", name="collar", pos=mm(0, 0, bottom + 3))
        ET.SubElement(collar, "geom", name="collar", type="cylinder",
                      size=mm(float(cup["od"]) / 2 + 4, 3), mass=str(probe_kg),
                      contype="1", conaffinity="1")
        return mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))

    def read(self, settle=1.0):
        """Settle and report what the pan would read, in grams."""
        model = self.model()
        data = mj.MjData(model)
        stiff = self.spec.get("balance.pan_stiffness_n_per_mm") * 1000
        for _ in range(int(settle / model.opt.timestep)):
            mj.mj_step(model, data)
        grams = abs(float(data.qpos[0])) * stiff / G * 1000 - PAN_KG * 1000
        true_g = self.spec.get("cup.mass_g") + self.spec.get("cup.fill_g")
        return {
            "reading_g": round(grams, 4),
            "true_g": round(true_g, 4),
            "error_mg": round((grams - true_g) * 1000, 2),
            "interference_mm": self.interference_mm,
            "probe_g": self.spec.get("probe.mass_g"),
        }

    def compare(self, steps=(0.0, 0.02, 0.05, 0.2)):
        """How much false weight each amount of collar interference puts into the reading."""
        clear = Pan(self.spec).read()
        rows = []
        for step in steps[1:]:
            touch = Pan(self.spec, interference_mm=step).read()
            rows.append({
                "interference_mm": step,
                "false_weight_mg": round(touch["reading_g"] * 1000 - clear["reading_g"] * 1000, 1),
            })
        real = self.spec.get("balance.real_stiffness_n_per_mm")
        analytic = [
            {
                "interference_um": um,
                "false_weight_mg": round(um / 1000 * real / G * 1e6),
            }
            for um in (1, 10, 100)
        ]
        return {
            "collar_clear": clear,
            "interference_in_this_soft_model": rows,
            "interference_analytic_on_a_real_cell": analytic,
            "model_limit": (
                "软刚度下 0.02–0.2 mm 的干涉只给出 0.1–0.3 mg，落在仿真噪声里，所以干涉量用解析式算："
                "假重 = 干涉量 × 称重传感器刚度。仿真在这里只能确认称量路径本身干净。"
            ),
            "readability_mg": self.spec.get("balance.cup_readability_mg"),
            "clearance_mm": self.spec.get("cup.collar_clearance_mm"),
        }
