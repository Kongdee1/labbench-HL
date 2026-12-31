"""Parametric concept assembly. All dimensions in mm. No drive interface."""

from dataclasses import dataclass
from pathlib import Path
import math
import tomllib

import cadquery as cq
import numpy as np

HERE = Path(__file__).parent
BASE = tomllib.loads((HERE.parent / "v3/parts.toml").read_text())
PARTS = BASE["parts"]
NAVY = "20354b"
ALLOY = "a7b7c6"
LIGHT = "e3ebef"
TEAL = "147d81"
GOLD = "ef9231"
DARK = "344459"
BLUE = "356dac"
IVORY = "dbe3ec"
RED = "cb554b"
HINGE = 6.5
SIDE = 88.0
SPACER = 68.0
SLIDE = 12.0
MODULE = 113 + 50.1 + 52.5
TIP = 18.0
SWEEP = 110.0
OPEN = 8.0
SLACK = 0.8
PLATE = 12.0
WRIST = 15.7
Z_RANGE = (245, 445)


def T(x=0, y=0, z=0):
    a = np.eye(4)
    a[:3, 3] = x, y, z
    return a


def R(angle, axis=2):
    a = np.eye(4)
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    i, j = (axis + 1) % 3, (axis + 2) % 3
    a[i, i] = a[j, j] = c
    a[i, j] = -s
    a[j, i] = s
    return a


def flip(angle):
    return T(y=HINGE) @ R(-angle, 0) @ T(y=-HINGE)


def placed(shape, mat):
    from OCP.gp import gp_Trsf

    tr = gp_Trsf()
    tr.SetValues(*mat[:3].ravel())
    return shape.moved(cq.Location(tr))


def box(x, y, z, w, d, h, rounding=0):
    b = cq.Workplane("XY").box(w, d, h)
    if rounding:
        b = b.edges("|Z").fillet(rounding)
    return b.val().translate((x, y, z))


def cylinder(r, z, h, x=0, y=0):
    return cq.Solid.makeCylinder(r, h, (x, y, z))


def tube(r, inner, z, h):
    return cylinder(r, z, h).cut(cylinder(inner, z - 1, h + 2))


def axle(r, x, length, y, z):
    return cq.Solid.makeCylinder(r, length, (x, y, z), (1, 0, 0))


def cone(lo, hi, z, h):
    return cq.Solid.makeCone(lo, hi, h, (0, 0, z))


def vpad(sign, apex, w, low, h, depth):
    t = w / math.sqrt(3)
    points = [(0, 0), (-t, -w), (depth, -w), (depth, w), (-t, w)]
    return (
        cq.Workplane("XY")
        .polyline([(sign * (apex + x), y) for x, y in points])
        .close()
        .extrude(h)
        .val()
        .translate((0, 0, low))
    )


@dataclass
class Part:
    name: str
    shape: cq.Shape
    color: str
    group: str


class Cell:
    def __init__(self, name):
        self.name = name
        self.parts = []
        self.p = PARTS[name] | PARTS[name]["estimate"]
        self.screw = name.startswith("c")
        self.plate = name.startswith("p")
        self.ep = not (self.screw or self.plate)
        self.x = 0 if not self.ep else -SIDE
        self.z = self.p["height"] + 5
        if self.plate:
            self.deck()
        else:
            self.vessel()
        if self.screw:
            self.rotary()
        else:
            self.pick()
        self.gantry()

    def add(self, n, s, c=LIGHT, g="static"):
        self.parts.append(Part(n, s, c, g))

    def deck(self):
        p = self.p
        self.add(
            "plate_skirt",
            box(0, 0, 7.5, p["width"], p["length"], 5, 3),
            IVORY,
            "object",
        )
        self.add(
            "plate_body",
            box(
                0,
                0,
                10 + (p["height"] - 5) / 2,
                p["upper_width"],
                p["upper_length"],
                p["height"] - 5,
                2,
            ),
            LIGHT,
            "object",
        )
        # Shallow row-index marks on the skirt distinguish both plate variants.
        for j in range(p["grid"][0]):
            u = (j - (p["grid"][0] - 1) / 2) * p["pitch"]
            self.add(
                "index_" + str(j),
                box(u, -p["length"] / 2 - 0.05, 7.5, 1.5, 0.1, 2),
                BLUE,
                "object",
            )
        self.add("plate_seat", box(0, 0, 2.5, 98, 139, 5, 5), TEAL, "fixture")
        for i in (-1, 1):
            for j in (-1, 1):
                self.add(
                    f"plate_stop_{i}_{j}",
                    box(i * 45.84, j * 51, 7, 4, 20, 4, 0.8),
                    TEAL,
                    "fixture",
                )

    def vessel(self):
        p = self.p
        r = p["diameter"] / 2
        bottom = 5
        h = self.z
        a = p["taper"]
        top = h - 1.0 if self.screw else h - 2.0
        self.add("taper", cone(p["tip"] / 2, r, bottom, a), LIGHT, "object")
        self.add(
            "barrel", tube(r, r - 0.8, bottom + a, top - bottom - a), LIGHT, "object"
        )
        low, high = (30, 77) if self.screw else (10, 27)
        # Two split inserts restrain the dry body. Nominal tangency only.
        self.add(
            "station_base",
            box(0, 0, 2.5, 90 if self.screw else 48, 54 if self.screw else 34, 5, 3),
            NAVY,
            "fixture",
        )
        for s in [-1, 1]:
            half = r + 7
            jaw = box(
                s * (half / 2 + 0.35),
                0,
                (low + high) / 2,
                half,
                r * 2 + 8,
                high - low,
                2,
            ).cut(cylinder(r, low - 1, high - low + 2))
            self.add("collet" + str(s), jaw, TEAL, "fixture")
            self.add(
                "post" + str(s),
                box(s * (r + 4), 0, (5 + low) / 2, 6, r * 2, low - 5, 1),
                ALLOY,
                "fixture",
            )
        # Protection volumes are used only for collision tests, never as solids in STEP.
        self.add("keep_mouth", cylinder(r + 0.15, top - 1.8, 2.0), RED, "keep_fixed")
        if self.screw:
            cr = p["cap"] / 2
            self.add(
                "thread_skirt",
                tube(cr, cr - 1.25, h - p["cap_h"], p["cap_h"] - 0.85),
                BLUE,
                "lid",
            )
            self.add("crown", cylinder(cr, h - 0.85, 0.85), BLUE, "lid")
            self.add(
                "keep_liner",
                cylinder(cr - 1.25, h - p["cap_h"] - 0.25, p["cap_h"] - 0.6),
                RED,
                "keep_moving",
            )
        else:
            self.add(
                "lid_shell",
                cylinder(6.5, h - 2, 2).cut(axle(0.85, -2, 4, HINGE, h - 1)),
                BLUE,
                "lid",
            )
            self.add(
                "tab",
                box(0, -8, h - 1, 5, 4, 2, 0.45).cut(cylinder(6.5, h - 3, 4)),
                BLUE,
                "lid",
            )
            self.add("hinge", axle(0.85, -2, 4, HINGE, h - 1), NAVY, "lid")
            # Rigid equivalent of the hinge web. An actual PP living hinge flexes.
            web = box(0, 5.9, h - 2.6, 3, 2.4, 1.2).cut(cylinder(r, h - 4, 3))
            self.add("hinge_root", web, BLUE, "object")
            self.add(
                "hinge_web",
                box(0, 6.8, h - 1.75, 3, 0.5, 0.5).cut(axle(0.85, -2, 4, HINGE, h - 1)),
                BLUE,
                "object",
            )
            self.add("plug", tube(4.25, 3.6, h - 4, 2), BLUE, "lid")
            self.add("keep_liner", cylinder(5.7, h - 4.15, 2.25), RED, "keep_moving")

    def pick(self):
        # Side attachment is outside the full 110 mm jaw travel.
        b = self.z - 15 if self.ep else 5 + 5.95
        x = self.x
        z = b + 14
        k = x + SIDE
        self.axis_z = z
        self.pivot_x = k
        self.mount = b + 152 + SPACER
        self.add("WSG_body", box(x, 0, b + 55 + 48.5, 146, 50, 97, 4), LIGHT, "carrier")
        self.add("WSG_band", box(x, -25.5, b + 68, 125, 1, 12), TEAL, "carrier")
        self.add(
            "spacer",
            box(x, 0, b + 152 + SPACER / 2, 68, 46, SPACER, 3).cut(
                box(x, 0, b + 152 + SPACER / 2, 54, 55, SPACER - 14, 3)
            ),
            ALLOY,
            "carrier",
        )
        gap = self.p["upper_width"] if self.plate else 40
        for s in [-1, 1]:
            self.add(
                "finger" + str(s),
                box(x + s * (gap / 2 + 8), 0, b + 27.5, 6, 16, 55, 1),
                NAVY,
                "finger",
            )
            self.add(
                "pad" + str(s),
                box(x + s * (gap / 2 + 2.5), 0, b + 3.5, 5, 16, 7, 0.8),
                GOLD,
                "finger",
            )
        self.add(
            "side_bridge", box(k + 13.5, HINGE, b + 65, 57, 20, 20), TEAL, "carrier"
        )
        self.add(
            "drop_link", box(k + 30, HINGE, z + 25.5, 12, 16, 31), ALLOY, "carrier"
        )
        self.add(
            "rocker_motor", box(k + 29.5, HINGE, z, 24, 20, 20, 2), NAVY, "carrier"
        )
        self.add("shaft", axle(2.8, k + 12.5, 5, HINGE, z), ALLOY, "rocker")
        self.add("lever", box(k + 11, -1, z, 3, 19, 4 + 2 * SLACK, 1), GOLD, "rocker")
        for side, label in [(-1, "under_lip"), (1, "press_top")]:
            self.add(
                label,
                box(k + 3.5, -8.7, z + side * (1.5 + SLACK), 12, 1.6, 1.0, 0.3),
                GOLD,
                "rocker",
            )

    def rotary(self):
        h = self.z
        base = h + TIP
        self.mount = base + MODULE + 20
        self.gap = self.p["cap"] / math.sqrt(3)
        self.add(
            "rear_beam", box(0, 25, self.mount - 4, 66, 84, 8, 3), ALLOY, "carrier"
        )
        self.add(
            "slide_rail", box(0, 54, base + 137.6, 28, 12, 180, 2), NAVY, "carrier"
        )
        # Brackets at both travel limits of a guided floating carriage.
        for label, level in (("low", 94), ("high", 198)):
            self.add(
                "limit_" + label,
                box(0, 43, base + level, 25, 10, 6, 1),
                GOLD,
                "carrier",
            )
        # Capture the rail on both sides. The brake block is an envelope only.
        # A holding brake or equivalent is necessary after thread disengagement.
        for side in (-1, 1):
            self.add(
                "rail_cheek" + str(side),
                box(side * 17, 54.25, base + 140, 5, 12.5, 76),
                TEAL,
                "float",
            )
        self.add("carriage_back", box(0, 62.75, base + 140, 39, 4.5, 76), TEAL, "float")
        self.add("brake", box(0, 69, base + 140, 26, 8, 30, 1), NAVY, "float")
        self.add("guide", box(0, 41.25, base + 140, 39, 13.5, 86, 2), TEAL, "float")
        self.add(
            "EHMD_upper",
            box(0, 3.25, base + 102.6 + 56.5, 56, 62.5, 113, 6),
            LIGHT,
            "float",
        )
        self.add("EHMD_drive", cylinder(28, base + 52.5, 50.1), NAVY, "float")
        self.add(
            "drive_band",
            cylinder(28.4, base + 70, 5).cut(cylinder(28, base + 69, 7)),
            TEAL,
            "float",
        )
        self.add("spindle", cylinder(10, base + 37, 15.5), ALLOY, "rotor")
        self.add("rotor", cylinder(33, base + 9, 28), NAVY, "rotor")
        for s in (-1, 1):
            g = "jaw" + str(s)
            self.add(
                "slider" + str(s),
                box(s * (self.gap + 1), 0, base + 4.5, 13, 19, 9, 1),
                ALLOY,
                g,
            )
            self.add(
                "claw" + str(s),
                box(s * (self.gap + 3.5), 0, h + 5, 5, 20, 26, 0.7),
                TEAL,
                g,
            )
            self.add("V_insert" + str(s), vpad(s, self.gap, 10, h - 8, 6, 1), GOLD, g)

    def gantry(self):
        x, z = self.x, self.mount
        self.flange = z + PLATE + WRIST
        # Matching registration hole pattern on the two sides of the shared face.
        for i in (0, 1):
            face = box(x, 0, z + i * 6 + 3, 78, 74, 6, 5)
            for a in (-1, 1):
                for b in (-1, 1):
                    face = face.cut(cylinder(2.75, z - 1, 14, x + a * 30, b * 28))
                face = face.cut(cylinder(2, z - 1, 14, x + a * 30, 0))
            self.add(
                "tool_plate" if i == 0 else "wrist_plate",
                face,
                TEAL if not i else NAVY,
                "carrier",
            )
        self.add("Mini45", cylinder(22.5, z + 12, WRIST, x), ALLOY, "carrier")
        self.add(
            "Z_ram", box(x, 0, self.flange + 165, 35, 35, 330, 2), ALLOY, "carrier"
        )
        self.add("table", box(0, 0, -12, 780, 700, 24, 8), DARK, "frame")
        for s in (-1, 1):
            for j in (-1, 1):
                self.add(
                    f"leg{s}_{j}",
                    box(s * 347, j * 301, 235, 42, 42, 470, 3),
                    ALLOY,
                    "frame",
                )
            self.add(
                "Y_rail" + str(s), box(s * 347, 0, 490, 52, 658, 40, 3), NAVY, "frame"
            )
            self.add(
                "Y_block" + str(s), box(s * 347, 65, 521, 52, 85, 22, 3), TEAL, "bridge"
            )
        self.add("X_beam", box(0, 65, 556, 748, 56, 48, 3), ALLOY, "bridge")
        self.add(
            "Z_guide",
            box(x, 0, 556, 76, 74, 72, 4).cut(box(x, 0, 556, 36, 36, 74, 2)),
            TEAL,
            "guide",
        )

    def transforms(
        self, angle=0, rise=0, approach=0, play=0, spread=0, lift=0, offset=(0, 0, 0)
    ):
        poses = {p.group: np.eye(4) for p in self.parts}
        if self.ep:
            rot = T(z=self.axis_z) @ flip(angle) @ T(z=-self.axis_z)
            align = T(*offset) @ T(approach) @ R(-angle, 0) @ T(z=play) @ R(angle, 0)
            for g in ("finger", "carrier"):
                poses[g] = align
            poses["rocker"] = align @ rot
            poses["lid"] = poses["keep_moving"] = rot
        elif self.screw:
            poses["carrier"] = T(*offset) @ T(z=lift)
            poses["float"] = poses["carrier"] @ T(z=rise)
            turn = T(z=rise + lift) @ R(angle)
            poses["rotor"] = T(*offset) @ turn
            for g in ("lid", "keep_moving"):
                poses[g] = turn
            for s in [-1, 1]:
                poses["jaw" + str(s)] = T(*offset) @ turn @ T(s * spread)
        elif self.plate:
            poses["carrier"] = poses["finger"] = T(*offset) @ T(z=lift)
            poses["rocker"] = poses["carrier"]
            poses["object"] = T(z=lift)
        dx, dy = poses["carrier"][:2, 3]
        poses["guide"] = T(dx, dy)
        poses["bridge"] = T(y=dy)
        return poses

    def export(self, path, **state):
        asm = cq.Assembly(name="LabBench_" + self.name)
        poses = self.transforms(**state)
        for p in self.parts:
            if p.group.startswith("keep"):
                continue
            color = cq.Color(*(int(p.color[i : i + 2], 16) / 255 for i in (0, 2, 4)))
            asm.add(placed(p.shape, poses[p.group]), name=p.name, color=color)
        asm.export(str(path))
        return len(asm.objects) - 1
