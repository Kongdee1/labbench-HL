"""Needle through a pierceable seal: a gate model, not a physics model of tearing.

MuJoCo has no tearing, so the seal is a thin elastic sheet the needle pushes against while the
model watches the axial force. Crossing the puncture force opens a gate: the sheet stops
blocking that needle and the puncture is counted. On withdrawal the gate closes again, which
stands for the elastomer closing over the hole. Past the allowed number of punctures the seal
is marked leaking, because nothing here models the hole growing.

What this model can answer: does the needle reach the liquid without exceeding its own axial
limit, how much travel the puncture takes, and whether the station stops at the right force.
What it cannot answer: sealing after repeated piercing, carryover, or how the elastomer ages.
Those need the bench tests listed in library/parts/lab-v1.json under septum-film.
"""

from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from .spec import Spec
from .seat import mm


@dataclass
class Puncture:
    spec: Spec
    speed_mm_s: float = 4.0
    offset_mm: float = 0.0  # how far the needle is off the seal's centre when it starts
    log: list = field(default_factory=list)

    def model(self):
        thickness = self.spec.get("septum.thickness_mm")
        od = self.spec.get("needle.od_mm")
        free = self.spec.get("needle.free_length_mm")
        bore = self.spec.get("needle-guide.bore_mm")
        root = ET.fromstring(
            "<mujoco><compiler angle='radian' autolimits='true'/>"
            "<option timestep='.0002' integrator='implicitfast' cone='elliptic' gravity='0 0 0'/>"
            "<default><geom type='box' solref='.002 1'/></default><worldbody/>"
            "<actuator/></mujoco>"
        )
        world = root.find("worldbody")
        vessel = ET.SubElement(world, "body", name="vessel")
        ET.SubElement(
            vessel, "geom", name="seal", size=mm(6, 6, thickness / 2), pos=mm(0, 0, -thickness / 2)
        )
        ET.SubElement(vessel, "geom", name="rim", size=mm(8, 8, 2), pos=mm(0, 0, -6), type="box")
        guard = self.spec.get("septum.target_radius_mm")
        for sign in (-1, 1):
            # A chamfered rim: an off-centre needle slides on the slope and is pushed sideways.
            ET.SubElement(vessel, "geom", name=f"wall{sign}", size=mm(2.5, 6, 1.0),
                          euler=f"0 {sign * 0.7854} 0", pos=mm(sign * (guard + 1.8), 0, 1.8))
        tool = ET.SubElement(world, "body", name="tool", pos=mm(self.offset_mm, 0, 6))
        ET.SubElement(tool, "joint", name="feed", type="slide", axis="0 0 -1", damping="1")
        ET.SubElement(
            tool, "geom", name="guide", type="cylinder", size=mm(bore, 4), pos=mm(0, 0, free + 4)
        )
        ET.SubElement(
            tool,
            "geom",
            name="needle",
            type="cylinder",
            size=mm(od / 2, free / 2),
            pos=mm(0, 0, free / 2),
            mass=".004",
        )
        ET.SubElement(
            root.find("actuator"),
            "position",
            name="feed",
            joint="feed",
            kp="20000",
            kv="60",
            ctrlrange="0 .02",
            forcerange="-20 20",
        )
        return mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))

    def push(self, force_limit=None, depth_mm=8.0):
        """Feed the needle down until it is through, it stops, or it hits its axial limit."""
        force_limit = force_limit or self.spec.get("needle.axial_force_limit_n")
        puncture = self.spec.get("septum.puncture_force_n")
        model = self.model()
        seal = mj.mj_name2id(model, mj.mjtObj.mjOBJ_GEOM, "seal")
        needle = mj.mj_name2id(model, mj.mjtObj.mjOBJ_GEOM, "needle")
        data = mj.MjData(model)
        through = False
        peak = 0.0
        side_peak = 0.0
        bend_limit = self.spec.get("needle.bend_limit_n", pick="low")
        self.log = []
        steps = int(depth_mm / self.speed_mm_s / model.opt.timestep)
        for i in range(steps):
            data.ctrl[0] = min(depth_mm, self.speed_mm_s * i * model.opt.timestep) / 1000
            mj.mj_step(model, data)
            axial = 0.0
            for c in range(data.ncon):
                con = data.contact[c]
                if needle in (con.geom1, con.geom2):
                    wrench = np.zeros(6)
                    mj.mj_contactForce(model, data, c, wrench)
                    # The wrench is in the contact frame, whose first axis is the normal.
                    world = con.frame.reshape(3, 3).T @ wrench[:3]
                    axial += abs(float(world[2]))
                    side_peak = max(side_peak, float(np.linalg.norm(world[:2])))
            peak = max(peak, axial)
            if side_peak > bend_limit:
                out = self.result("bent", peak, data, force_limit, puncture)
                out["side_force_n"] = round(side_peak, 3)
                return out
            if axial > force_limit:
                return self.result("stopped", peak, data, force_limit, puncture)
            if axial >= puncture and not through:
                through = True
                model.geom_contype[seal] = 0  # the gate opens: the needle is through
                model.geom_conaffinity[seal] = 0
                self.log.append({"step": i, "force_n": round(axial, 3)})
        out = self.result("through" if through else "blocked", peak, data, force_limit, puncture)
        out["side_force_n"] = round(side_peak, 3)
        out["offset_mm"] = self.offset_mm
        return out

    def result(self, outcome, peak, data, limit, puncture):
        return {
            "outcome": outcome,
            "peak_force_n": round(float(peak), 3),
            "puncture_force_n": puncture,
            "axial_limit_n": limit,
            "travel_mm": round(float(data.qpos[0] * 1000), 3),
            "assumed_inputs": self.spec.assumed(),
        }

    def series(self, punctures=None):
        """Pierce the same seal repeatedly and say when it may no longer be trusted."""
        allowed = int(self.spec.get("septum.punctures_allowed", pick="low"))
        punctures = punctures or allowed + 2
        out = []
        for n in range(1, punctures + 1):
            run = self.push()
            run["puncture_no"] = n
            run["sealed"] = n <= allowed
            run["note"] = "" if n <= allowed else f"超过 {allowed} 次，密封不再可信，须换膜"
            out.append(run)
        return {"allowed": allowed, "runs": out}


def aim(spec=None, offsets=(0.0, 1.0, 2.0, 3.0, 4.0)):
    """How far off centre the needle may start before it hits the guard wall and bends."""
    spec = spec or Spec()
    rows = []
    for off in offsets:
        run = Puncture(spec, offset_mm=off).push()
        rows.append({"offset_mm": off, "outcome": run["outcome"],
                     "side_force_n": run.get("side_force_n", 0.0)})
    good = [r["offset_mm"] for r in rows if r["outcome"] == "through"]
    return {"sweep": rows, "aim_tolerance_mm": max(good) if good else 0.0,
            "bend_limit_n": spec.get("needle.bend_limit_n", pick="low")}
