"""Placing the carrier with the real gantry and jaws, not by dropping it.

seat.py answers what the seat does once the carrier is let go. This answers the action a skill
actually performs: carry the carrier over, lower it, dither while still holding so the seat can
pull it home, let go, and check where it ended. The gantry, jaws and their limits come from
labbench/workcell.xml, which is read and never modified: frozen records pin its hash.
"""

from dataclasses import dataclass
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from .seat import BALL, CENTRE, Seat, heights, mm
from .spec import Spec

CELL = "labbench/workcell.xml"


@dataclass
class Place:
    spec: Spec
    seat_xy: tuple = (0.0, 0.0)  # where the seat sits on the deck, m
    grip_mm: float = 0.0  # jaw opening on the carrier's grip face, filled in from the library

    def __post_init__(self):
        self.grip_mm = self.grip_mm or self.spec.get("carrier.grip_width_mm")

    def model(self, start=(0.0, 0.0, 6.0)):
        """The development cell with a seat bolted to the deck and the carrier in the jaws."""
        from .spec import ROOT

        root = ET.fromstring((ROOT / CELL).read_text())
        world = root.find("worldbody")
        h = heights()
        seat = Seat(self.spec)
        pts = seat.points()
        sx, sy = self.seat_xy
        base = ET.SubElement(world, "body", name="seat", pos=mm(sx * 1000, sy * 1000, 0))
        for i in range(3):
            a = 2 * np.pi * i / 3
            x, y = pts["socket"]
            r = (BALL + 2.5) / 2**0.5
            ET.SubElement(base, "geom", name=f"socket{i}", type="sphere", size=mm(2.5),
                          pos=mm(x + r * np.cos(a), y + r * np.sin(a), h["socket_z"]))
        x, y = pts["vee"]
        for sign in (-1, 1):
            ET.SubElement(base, "geom", name=f"rod{sign}", type="cylinder", size=mm(2.5, 14),
                          euler="0 1.5707963 0", pos=mm(x, y + sign * h["rod_y"], h["rod_z"]))
        x, y = pts["flat"]
        ET.SubElement(base, "geom", name="flat", size=mm(14, 14, 3), pos=mm(x, y, h["flat_z"] - 3))

        plate = self.spec.part("carrier-a")["spec"]
        length, width = plate["footprint"]
        thick = float(plate["thickness"])
        mass = self.spec.get("carrier.mass_g") / 1000
        dx, dy, dz = start
        body = ET.SubElement(world, "body", name="carrier",
                             pos=mm(sx * 1000 + dx, sy * 1000 + dy, dz))
        ET.SubElement(body, "freejoint", name="carrier_free")
        ET.SubElement(body, "geom", name="plate", size=mm(length / 2, width / 2, thick / 2),
                      pos=mm(0, 0, CENTRE + thick / 2), mass=str(mass * 0.8),
                      friction=mm(600, 5, 0.1))
        # The face the jaws hold: narrower than the plate, because the jaws open to 72 mm.
        ET.SubElement(body, "geom", name="grip", size=mm(self.grip_mm / 2, 10, 12),
                      pos=mm(0, 0, CENTRE + thick + 12), mass=str(mass * 0.2),
                      friction="1.6 .005 .0001")
        for name, (x, y) in pts.items():
            ET.SubElement(body, "geom", name=f"ball_{name}", type="sphere", size=mm(BALL),
                          pos=mm(x, y, CENTRE), mass="0")
        return mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))

    def run(self, offset_mm=(0.6, 0.0), dither=True, seconds=2.6, release_high=False,
            dither_after=False):
        """Carry, lower, dither while holding, release, then report where the carrier ended."""
        model = self.model()
        data = mj.MjData(model)
        keys = ["x", "y", "z", "left", "right"]
        act = {k: mj.mj_name2id(model, mj.mjtObj.mjOBJ_ACTUATOR, k) for k in keys}
        free = model.jnt_qposadr[mj.mj_name2id(model, mj.mjtObj.mjOBJ_JOINT, "carrier_free")]
        hold = (self.grip_mm / 2 - 1.0) / 1000  # each jaw, a millimetre into the face
        open_ = 0.034
        ox, oy = np.array(offset_mm) / 1000
        if release_high:
            # Let go a millimetre above the seat: the carrier falls the last bit on its own.
            plan = [(0.4, ox, oy, 0.040, hold), (0.8, ox, oy, 0.0165, hold),
                    (1.0, ox, oy, 0.0165, open_)]
        else:
            plan = [
                (0.4, ox, oy, 0.040, hold),   # lifted, holding, a little off target
                (1.0, ox, oy, 0.0155, hold),  # lowered onto the seat, still holding
            ]
        if dither:
            plan += [(1.6, ox, oy, 0.0155, hold)]
        plan += [(2.4, ox, oy, 0.0155, open_), (seconds, ox, oy, 0.050, open_)]
        hz = self.spec.get("seat.dither_hz")
        swing = self.spec.get("seat.dither_travel_mm") / 1000.0  # position command, not force
        for step in range(int(seconds / model.opt.timestep)):
            t = step * model.opt.timestep
            target = next(p for p in plan if t <= p[0])
            _, tx, ty, tz, gap = target
            if dither_after and 2.0 < t <= 2.4:
                # Nudge with the jaws already open: they still cage the face, so the seat leads.
                tx = tx + swing * np.sin(2 * np.pi * hz * t)
                ty = ty + swing * np.cos(2 * np.pi * hz * t)
            if dither and 1.0 < t <= 1.6:
                tx = tx + swing * np.sin(2 * np.pi * hz * t)
                ty = ty + swing * np.cos(2 * np.pi * hz * t)
            data.ctrl[act["x"]], data.ctrl[act["y"]], data.ctrl[act["z"]] = tx, ty, tz
            data.ctrl[act["left"]] = data.ctrl[act["right"]] = gap
            mj.mj_step(model, data)
        x, y, z = (data.qpos[free : free + 3] * 1000) - np.array([0, 0, 0])
        quat = data.qpos[free + 3 : free + 7]
        angles = np.empty(3)
        mj.mju_quat2Vel(angles, quat / np.linalg.norm(quat), 1.0)
        return {
            "offset_mm": list(offset_mm),
            "dither": dither,
            "dither_after_release": dither_after,
            "released_above_the_seat": release_high,
            "x_mm": round(float(x), 4),
            "y_mm": round(float(y), 4),
            "z_mm": round(float(z), 4),
            "tilt_deg": round(float(np.rad2deg(np.linalg.norm(angles[:2]))), 3),
            "seated": bool(abs(x) < 0.05 and abs(y) < 0.05 and abs(z) < 0.05),
        }

    def compare(self, offset_mm=(0.6, 0.0)):
        """Which part of the action does the work: holding it down, or shaking it?"""
        return {
            "held_down_then_dithered": self.run(offset_mm, True),
            "held_down_no_dither": self.run(offset_mm, False),
            "released_above_the_seat": self.run(offset_mm, False, release_high=True),
            "dithered_after_release": self.run(offset_mm, False, dither_after=True),
        }
