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

from .seat import BALL, CENTRE, SOCKET, Seat, heights, mm
from .spec import Spec

CELL = "labbench/workcell.xml"


@dataclass
class Place:
    spec: Spec
    seat_xy: tuple = (0.0, 0.0)  # where the seat sits on the deck, m
    grip_mm: float = 0.0  # jaw opening on the carrier's grip face, filled in from the library
    lead_in_mm: float = None  # seat lead-in; None takes the library's requirement
    socket_clock_deg: float = 0.0  # how the socket's three balls are rotated about its centre
    socket_balls: int = 12  # a ring standing in for the machined cone; 3 is the old trihedral

    def __post_init__(self):
        self.grip_mm = self.grip_mm or self.spec.get("carrier.grip_width_mm")

    def model(self, start=(0.0, 0.0, 6.0)):
        """The development cell with a seat bolted to the deck and the carrier in the jaws."""
        from .spec import ROOT

        root = ET.fromstring((ROOT / CELL).read_text())
        world = root.find("worldbody")
        lead = self.spec.get("seat.lead_in_mm") if self.lead_in_mm is None else self.lead_in_mm
        socket = SOCKET + lead
        h = heights(socket)
        # The cell's XML defaults every geom to 0.9. The seat's own contacts have to run at the
        # registered steel-on-steel figure instead: at 0.9 a 45 degree slope can never pull the
        # carrier home, so any capture measured against the default is meaningless.
        steel = f"{self.spec.get('seat.friction_steel')} .005 .0001"
        seat = Seat(self.spec)
        pts = seat.points()
        sx, sy = self.seat_xy
        base = ET.SubElement(world, "body", name="seat", pos=mm(sx * 1000, sy * 1000, 0))
        for i in range(self.socket_balls):
            a = 2 * np.pi * i / self.socket_balls + np.radians(self.socket_clock_deg)
            x, y = pts["socket"]
            r = (BALL + socket) / 2**0.5
            ET.SubElement(base, "geom", name=f"socket{i}", type="sphere", size=mm(socket),
                          friction=steel,
                          pos=mm(x + r * np.cos(a), y + r * np.sin(a), h["socket_z"]))
        x, y = pts["vee"]
        for sign in (-1, 1):
            ET.SubElement(base, "geom", name=f"rod{sign}", type="cylinder", size=mm(socket, 14),
                          friction=steel,
                          euler="0 1.5707963 0", pos=mm(x, y + sign * h["rod_y"], h["rod_z"]))
        x, y = pts["flat"]
        ET.SubElement(base, "geom", name="flat", size=mm(14, 14, 3), friction=steel,
                      pos=mm(x, y, h["flat_z"] - 3))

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
        # It has to stand clear of the plate. The cell's fingers are 60 mm long and close to
        # 58 mm across the face, while the plate is 128 mm wide, so fingers centred on a face
        # sitting straight on the plate drive their lower half into the plate itself. The face
        # centre therefore needs a pedestal: plate top + half a finger + a little margin.
        grip_z = CENTRE + thick + self.FINGER_HALF_MM + self.GRIP_MARGIN_MM
        if grip_z > CENTRE + thick + 12:
            ET.SubElement(body, "geom", name="pedestal",
                          size=mm(self.grip_mm / 4, 10, (grip_z - 12 - CENTRE - thick) / 2),
                          pos=mm(0, 0, (CENTRE + thick + grip_z - 12) / 2), mass="0")
        ET.SubElement(body, "geom", name="grip", size=mm(self.grip_mm / 2, 10, 12),
                      pos=mm(0, 0, grip_z), mass=str(mass * 0.2),
                      friction="1.6 .005 .0001")
        self.grip_z_mm = grip_z
        for name, (x, y) in pts.items():
            ET.SubElement(body, "geom", name=f"ball_{name}", type="sphere", size=mm(BALL),
                          friction=steel, pos=mm(x, y, CENTRE), mass="0")
        return mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))

    # Pad centre height, measured from the cell: pads span 60 mm around it.
    PAD_OFFSET_MM = 28.8
    FINGER_HALF_MM = 30.0  # half a finger's length, from the cell's pad geometry
    GRIP_MARGIN_MM = 2.0
    CARRY_MM = 12.5  # how high the carrier is held before it is lowered

    def run(self, offset_mm=(0.6, 0.0), dither=True, seconds=2.6, release_high=False,
            dither_after=False, report_carry=False):
        """Carry, lower, dither while holding, release, then report where the carrier ended."""
        # The carrier starts clamped in the jaws, off target and above the seat. Starting it
        # loose over the seat would let it fall in before the jaws matter, which tests nothing.
        ox, oy = np.array(offset_mm)
        model = self.model(start=(ox, oy, self.CARRY_MM))
        data = mj.MjData(model)
        keys = ["x", "y", "z", "left", "right"]
        act = {k: mj.mj_name2id(model, mj.mjtObj.mjOBJ_ACTUATOR, k) for k in keys}
        free = model.jnt_qposadr[mj.mj_name2id(model, mj.mjtObj.mjOBJ_JOINT, "carrier_free")]
        # The jaw command is half the clear opening plus the pad's half width; the cell gives
        # 2 mm of clear opening at 0.001 and 72 mm at 0.036, so this leaves 1 mm of interference
        # per side on the grip face.
        hold = (self.grip_mm / 2 - 1.0) / 1000
        open_ = 0.034
        high = (self.CARRY_MM + self.grip_z_mm + 5.0 - self.PAD_OFFSET_MM) / 1000
        down = (self.grip_z_mm + 5.0 - self.PAD_OFFSET_MM) / 1000
        # Start the whole cell in the grasped pose: jaws at the hold command and the tool already
        # at the carry height. Left at their rest values the tool sits 100 mm up with the jaws
        # shut, so the carrier is unsupported while the servos drive down, and it falls into the
        # seat before the jaws have touched it. That is what an earlier version of this model did.
        start_pose = {"left": hold, "right": hold, "z": high,
                      "x": offset_mm[0] / 1000, "y": offset_mm[1] / 1000}
        for name, value in start_pose.items():
            jid = mj.mj_name2id(model, mj.mjtObj.mjOBJ_JOINT, name)
            data.qpos[model.jnt_qposadr[jid]] = value
        mj.mj_forward(model, data)
        ox, oy = np.array(offset_mm) / 1000
        if release_high:
            # Let go a millimetre above the seat: the carrier falls the last bit on its own.
            plan = [(0.6, ox, oy, high, hold), (1.2, ox, oy, down + 0.001, hold),
                    (1.4, ox, oy, down + 0.001, open_)]
        else:
            plan = [
                (0.6, ox, oy, high, hold),  # held off target, above the seat
                (1.2, ox, oy, down, hold),  # lowered onto the seat, still holding
            ]
        if dither:
            plan += [(1.8, ox, oy, down, hold)]
        plan += [(2.4, ox, oy, down, open_), (seconds, ox, oy, 0.050, open_)]
        hz = self.spec.get("seat.dither_hz")
        swing = self.spec.get("seat.dither_travel_mm") / 1000.0  # position command, not force
        for step in range(int(seconds / model.opt.timestep)):
            t = step * model.opt.timestep
            target = next(p for p in plan if t <= p[0])
            _, tx, ty, tz, gap = target
            if dither_after and 2.4 < t <= 2.8:
                # Nudge with the jaws already open: they still cage the face, so the seat leads.
                tx = tx + swing * np.sin(2 * np.pi * hz * t)
                ty = ty + swing * np.cos(2 * np.pi * hz * t)
            if dither and 1.2 < t <= 1.8:
                tx = tx + swing * np.sin(2 * np.pi * hz * t)
                ty = ty + swing * np.cos(2 * np.pi * hz * t)
            data.ctrl[act["x"]], data.ctrl[act["y"]], data.ctrl[act["z"]] = tx, ty, tz
            data.ctrl[act["left"]] = data.ctrl[act["right"]] = gap
            mj.mj_step(model, data)
            if abs(t - 0.6) < model.opt.timestep:  # the moment the lowering begins
                carried = data.qpos[free + 2] * 1000
        x, y, z = (data.qpos[free : free + 3] * 1000) - np.array([0, 0, 0])
        quat = data.qpos[free + 3 : free + 7]
        angles = np.empty(3)
        mj.mju_quat2Vel(angles, quat / np.linalg.norm(quat), 1.0)
        if report_carry:
            return {"carry_height_mm": round(float(carried), 3)}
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

    def carried_height_mm(self, offset_mm=(0.5, 0.0)):
        """How high the carrier still is when the lowering starts: proof that it is held."""
        return self.run(offset_mm, dither=False, report_carry=True)["carry_height_mm"]

    def cradle(self, steps=(0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 2.5),
               axes=("+x", "-x", "+y", "-y")):
        """The largest placement error that still seats, in each direction, carried in clamped."""
        out = {}
        for axis in axes:
            good = []
            for step in steps:
                vector = {"+x": (step, 0.0), "-x": (-step, 0.0),
                          "+y": (0.0, step), "-y": (0.0, -step)}[axis]
                if self.run(vector, dither=False)["seated"]:
                    good.append(step)
                else:
                    break
            out[axis] = max(good) if good else 0.0
        return {"per_axis_mm": out, "worst_mm": min(out.values())}

    def compare(self, offset_mm=(0.6, 0.0)):
        """Which part of the action does the work: holding it down, or shaking it?"""
        return {
            "held_down_then_dithered": self.run(offset_mm, True),
            "held_down_no_dither": self.run(offset_mm, False),
            "released_above_the_seat": self.run(offset_mm, False, release_high=True),
            "dithered_after_release": self.run(offset_mm, False, dither_after=True),
        }
