"""Rigid, single-piece A-head opener in mm. Geometry only, no hardware interface."""

from pathlib import Path

import cadquery as cq
import numpy as np

from ..v4 import assembly as base

HERE = Path(__file__).parent
PARTS = base.PARTS
RADIUS = 2.0
FACE_Y = -25.0
CENTER_Y = FACE_Y - RADIUS
EAR_Y = -8.7
HALF_EAR = 1.0
CLEAR = 1.0
RETRACT = 8
ARC = int(base.SWEEP)


def blade():
    """Local origin at the working line. R3 at the toe and R4 at the shoulder."""
    r = RADIUS
    profile = (
        cq.Workplane("XZ", origin=(0, r, 0))
        .moveTo(-24, -r)
        .lineTo(-5, -r)
        .lineTo(-5, r)
        .lineTo(-6.5, r)
        .radiusArc((-9.5, r + 3), 3)
        .lineTo(-9.5, 88)
        .lineTo(-46, 88)
        .lineTo(-46, 62)
        .lineTo(-28, 62)
        .radiusArc((-24, 58), 4)
        .close()
        .extrude(2 * r)
        .val()
    )
    # Same stock, rounded on the last 8 mm. No roller or joint.
    part = profile.fuse(base.axle(r, -6, 9, 0, 0)).clean()
    for x in (-38, -22):
        for z in (69, 81):
            part = part.cut(cq.Solid.makeCylinder(2.25, 8, (x, 4, z), (0, -1, 0)))
    assert len(part.Solids()) == 1 and part.isValid()
    return part.Solids()[0]


def sweep(closing=False):
    """Approach from -X, take up normal clearance, follow ear and clear it."""
    first, last = (ARC, 0) if closing else (0, ARC)
    for x in range(-RETRACT, 1):
        yield dict(angle=first, approach=x, gap=CLEAR, closing=closing)
    for i in range(1, 5):
        yield dict(angle=first, gap=CLEAR * (1 - i / 5), closing=closing)
    for i in range(ARC + 1):
        yield dict(angle=ARC - i if closing else i, closing=closing)
    for i in range(1, 6):
        yield dict(angle=last, gap=CLEAR * i / 5, closing=closing)
    for x in range(1, RETRACT + 1):
        yield dict(angle=last, approach=-x, gap=CLEAR, closing=closing)


class Cell(base.Cell):
    def pick(self):
        # Keep the archived gripper envelope, replacing its entire side mechanism.
        super().pick()
        self.parts = [
            p
            for p in self.parts
            if p.group != "rocker"
            and p.name not in {"side_bridge", "drop_link", "rocker_motor"}
        ]
        self.add(
            "blade",
            blade().translate((self.x + base.SIDE, CENTER_Y, self.axis_z)),
            base.GOLD,
            "carrier",
        )

    def transforms(
        self, *, angle=0, closing=False, gap=0, approach=0, offset=(0, 0, 0), **kwargs
    ):
        if not self.ep:
            poses = super().transforms(angle=angle, offset=offset, **kwargs)
            poses.pop("rocker", None)
            return poses
        if kwargs:
            raise TypeError(f"Unknown flip parameters: {list(kwargs)}")
        # Only the lid rotates. Its local normal changes direction past vertical.
        z = self.axis_z
        rot = base.T(z=z) @ base.flip(angle) @ base.T(z=-z)
        normal = (1 if closing else -1) * (HALF_EAR + RADIUS + gap)
        target = rot @ [approach, EAR_Y, z + normal, 1]
        xyz = target[:3] - [0, CENTER_Y, z] + np.array(offset)
        poses = {p.group: np.eye(4) for p in self.parts}
        poses["lid"] = poses["keep_moving"] = rot
        poses["carrier"] = poses["finger"] = base.T(*xyz)
        poses["guide"] = base.T(*xyz[:2])
        poses["bridge"] = base.T(y=xyz[1])
        return poses
