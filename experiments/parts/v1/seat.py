"""Carrier on a kinematic seat: geometry plus a drop test for repeatable seating.

The seat is a Kelvin clamp: a trihedral socket built from three balls, a vee built from two
rods, and a flat. Six point contacts, so the carrier has no freedom left once it is down.
The earlier spec in the library said two vees and a flat, which is five contacts and leaves
one freedom; that is corrected here and in library/parts/lab-v1.json.
"""

from dataclasses import dataclass
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from .spec import Spec

BALL = 3.0  # carrier ball radius, mm
SOCKET = 2.5  # socket ball and vee rod radius, mm
RING = (BALL + SOCKET) / 2**0.5  # socket ball ring radius: 45 degree contact, mm
CENTRE = 15.0  # height of every carrier ball centre when seated, mm


def mm(*values):
    return " ".join(str(float(v) / 1000) for v in values)


def heights(socket=SOCKET):
    """Where each feature sits so all three carrier balls rest at the same height.

    `socket` is the radius of the socket balls and vee rods. Making it larger is how a lead-in
    is built: the 45 degree guiding surface reaches further out, so a carrier arriving off
    target still meets a slope that points inward instead of landing on the rim.
    """
    half = (BALL + socket) / np.sqrt(2)  # 45 degrees, so the restoring slope stays 1:1
    return {"socket_z": CENTRE - half, "rod_z": CENTRE - half, "rod_y": half, "flat_z": CENTRE - BALL}


@dataclass
class Seat:
    spec: Spec
    lift: float = 1.5  # how far above the seat the carrier starts, mm
    shift: float = 1.0  # lateral offset at release, mm
    yaw: float = 0.6  # yaw error at release, degrees

    def points(self):
        span = self.spec.get("seat.span_mm")
        pair = self.spec.get("seat.pair_offset_mm")
        offset = self.spec.get("seat.flat_offset_mm")
        return {"socket": (-span / 2, pair), "vee": (span / 2, pair), "flat": (0.0, offset)}

    def model(self):
        h = heights()
        pts = self.points()
        plate = self.spec.part("carrier-a")["spec"]
        length, width = plate["footprint"]
        thick = float(plate["thickness"])
        mass = self.spec.get("carrier.mass_g") / 1000
        fric = self.spec.get("seat.friction_steel")
        root = ET.fromstring(
            "<mujoco><compiler angle='radian' autolimits='true'/><option timestep='.0005' integrator='implicitfast' cone='elliptic'/>"
            f"<default><geom type='box' solref='.004 1' friction='{fric} .005 .0001'/></default>"
            "<worldbody/></mujoco>"
        )
        world = root.find("worldbody")
        base = ET.SubElement(world, "body", name="seat")
        ET.SubElement(base, "geom", name="plinth", size=mm(160, 120, 5), pos=mm(0, 0, 5))
        x, y = pts["socket"]
        for i in range(3):
            a = 2 * np.pi * i / 3
            ET.SubElement(
                base,
                "geom",
                name=f"socket{i}",
                type="sphere",
                size=mm(SOCKET),
                pos=mm(x + RING * np.cos(a), y + RING * np.sin(a), h["socket_z"]),
            )
        x, y = pts["vee"]
        for sign in (-1, 1):
            ET.SubElement(
                base,
                "geom",
                name=f"rod{sign}",
                type="cylinder",
                size=mm(SOCKET, 14),
                euler="0 1.5707963 0",
                pos=mm(x, y + sign * h["rod_y"], h["rod_z"]),
            )
        x, y = pts["flat"]
        ET.SubElement(base, "geom", name="flat", size=mm(14, 14, 3), pos=mm(x, y, h["flat_z"] - 3))

        carrier = ET.SubElement(world, "body", name="carrier")
        ET.SubElement(carrier, "freejoint", name="carrier_free")
        ET.SubElement(
            carrier,
            "geom",
            name="plate",
            size=mm(length / 2, width / 2, thick / 2),
            pos=mm(0, 0, CENTRE + thick / 2),
            mass=str(mass),
        )
        for name, (x, y) in pts.items():
            ET.SubElement(
                carrier,
                "geom",
                name=f"ball_{name}",
                type="sphere",
                size=mm(BALL),
                pos=mm(x, y, CENTRE),
                mass="0",
            )
        return mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))

    def drop(self, seed, settle=1.2):
        """Release the carrier slightly off and return where it settles, in mm and degrees."""
        model = self.model()
        data = mj.MjData(model)
        rng = np.random.default_rng([seed, 9091])
        dx, dy = rng.uniform(-self.shift, self.shift, 2)
        yaw = np.deg2rad(rng.uniform(-self.yaw, self.yaw))
        data.qpos[:3] = np.array([dx, dy, self.lift]) / 1000
        data.qpos[3:7] = [np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)]
        for _ in range(int(settle / model.opt.timestep)):
            mj.mj_step(model, data)
        quat = data.qpos[3:7]
        angles = np.empty(3)
        mj.mju_quat2Vel(angles, quat / np.linalg.norm(quat), 1.0)
        return {
            "seed": seed,
            "released_mm": [float(dx), float(dy)],
            "x_mm": float(data.qpos[0] * 1000),
            "y_mm": float(data.qpos[1] * 1000),
            "z_mm": float(data.qpos[2] * 1000),
            "tilt_deg": float(np.rad2deg(np.linalg.norm(angles[:2]))),
            "yaw_deg": float(np.rad2deg(angles[2])),
            "resting": bool(np.abs(data.qvel[:3]).max() < 1e-4),
        }

    def repeatability(self, seeds=range(701, 713)):
        runs = [self.drop(seed) for seed in seeds]
        seated = [r for r in runs if r["resting"]]
        spread = {
            axis: float(np.ptp([r[f"{axis}_mm"] for r in seated])) if seated else None
            for axis in "xyz"
        }
        return {
            "runs": runs,
            "seated": len(seated),
            "spread_mm": spread,
            "tilt_max_deg": float(max((r["tilt_deg"] for r in seated), default=0.0)),
            "target_mm": self.spec.get("seat.repeatability_mm"),
        }

    def capture(self, offsets=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8), tol=0.01):
        """Largest placement error the seat still pulls home, along the socket-vee line."""
        found = []
        for off in offsets:
            seat = Seat(self.spec, lift=self.lift, shift=off, yaw=self.yaw)
            worst = 0.0
            for sign in (-1, 1):
                model = seat.model()
                data = mj.MjData(model)
                data.qpos[:3] = np.array([sign * off, 0.0, self.lift]) / 1000
                for _ in range(int(1.0 / model.opt.timestep)):
                    mj.mj_step(model, data)
                worst = max(worst, float(abs(data.qpos[0]) * 1000))
            found.append({"offset_mm": off, "left_mm": round(worst, 4), "homed": worst <= tol})
        homed = [f["offset_mm"] for f in found if f["homed"]]
        return {"sweep": found, "capture_mm": max(homed) if homed else 0.0, "tolerance_mm": tol}

    def dither(self, offset, force_n=0.5, hz=30.0, seconds=0.3, settle=0.5):
        """Land the carrier off-centre, then shake it gently sideways and see where it ends."""
        model = self.model()
        data = mj.MjData(model)
        body = mj.mj_name2id(model, mj.mjtObj.mjOBJ_BODY, "carrier")
        data.qpos[:3] = np.array([offset, 0.0, self.lift]) / 1000
        for _ in range(int(0.4 / model.opt.timestep)):
            mj.mj_step(model, data)
        landed = float(data.qpos[0] * 1000)
        steps = int(seconds / model.opt.timestep)
        for i in range(steps):
            t = i * model.opt.timestep
            data.xfrc_applied[body, 0] = force_n * np.sin(2 * np.pi * hz * t)
            data.xfrc_applied[body, 1] = force_n * np.cos(2 * np.pi * hz * t)
            mj.mj_step(model, data)
        data.xfrc_applied[body] = 0
        for _ in range(int(settle / model.opt.timestep)):
            mj.mj_step(model, data)
        return {
            "offset_mm": offset,
            "landed_mm": round(landed, 4),
            "after_mm": round(float(data.qpos[0] * 1000), 4),
            "y_mm": round(float(data.qpos[1] * 1000), 4),
            "force_n": force_n,
        }
