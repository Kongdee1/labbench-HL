"""Concept envelopes in mm. No vendor solids, mounting features or load certification."""

from itertools import product
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE.parents[2] / "library/assemblies/diy-v1.json").read_text())
# Frame datum. The tool is ahead of the beam. Dimensions other than catalogue lengths are allowances.
B = json.loads((HERE.parents[2] / "library/assemblies/diy-layout-b.json").read_text())
OFFSET = B["tool_y_offset_mm"]


def shapes(x, y, z):
    width, depth, _ = B["deck_mm"]
    spacing = B["rail_spacing_mm"]
    X, Y, Z = (axis["body_mm"] for axis in SPEC["axes"])
    yield "base", "deck", (0, 0, -12), (width, depth, 24)
    for sign in (-1, 1):
        u = sign * spacing / 2
        for j in (-1, 1):
            yield "base", f"post{sign}_{j}", (u, j * 380, 160), (40, 80, 320)
        yield "base", f"side{sign}", (u, 0, 360), (40, 920, 80)
        yield "base", f"Y{sign}", (u, 0, 435), (86, Y, 70)
        yield "motor", f"Ymotor{sign}", (u, Y / 2 + 90, 435), (70, 180, 70)
        yield "bridge", f"foot{sign}", (u, y, 480), (86, 110, 20)
    yield "bridge", "cross", (0, y, 550), (B["beam_length_mm"], 80, 120)
    yield "bridge", "X", (0, y - 75, 550), (X, 70, 86)
    yield "motor", "Xmotor", (X / 2 + 90, y - 75, 550), (180, 70, 70)
    yield "slide", "bracket", (x, y - 124.5, 522.5), (96, 29, 145)
    ty = y - OFFSET
    yield "slide", "Z", (x, ty, z + 138 + Z / 2), (60, 52, Z)
    yield "motor", "Zmotor", (x, ty, z + 138 + Z + 100), (70, 70, 200)
    yield "tool", "back", (x, ty, z + 134), (116, 54, 8)
    yield "tool", "palm", (x, ty, z + 95), (110, 46, 70)
    yield "tool", "port", (x + 59.25, ty, z + 110), (8.5, 40, 24)
    for sign in (-1, 1):
        yield "tool", f"finger{sign}", (x + sign * 38.5, ty, z + 30), (7, 20, 60)
    yield "cable", "Yclearance", (-560, 0, 325), (80, 950, 120)
    yield "cable", "Xclearance", (0, y + 95, 560), (1010, 100, 100)
    yield "cable", "Zclearance", (x, ty - 90, z + 600), (100, 90, 490)


def bounds(usable=None):
    h = [v / 2 for v in (usable or SPEC["usable_mm"])]
    if h[0] + 63.5 >= B["rail_spacing_mm"] / 2 - 20 or 2 + h[2] * 2 + 138 >= 400:
        raise ValueError("Tool-side interference: redraw the cross section")
    if h[1] + OFFSET + 45 > B["deck_mm"][1] / 2:
        raise ValueError("Tool exceeds the deck")
    points = []
    for x, y, z in product((-h[0], h[0]), (-h[1], h[1]), (2, 2 + 2 * h[2])):
        for _, _, p, d in shapes(x, y, z):
            for s in (-1, 1):
                points.append([a + s * b / 2 for a, b in zip(p, d)])
    return dict(
        low_mm=list(map(min, zip(*points))),
        high_mm=list(map(max, zip(*points))),
        tool_centre_mm=[0, -OFFSET, h[2] + 2],
        side_reserve_mm=B["rail_spacing_mm"] / 2 - 20 - h[0] - 63.5,
    )


def build():
    import cadquery as cq

    colours = {
        "base": "b4bbc7",
        "bridge": "2c5469",
        "slide": "2a887e",
        "motor": "273440",
        "tool": "dc862f",
        "cable": "a094ab",
    }
    assembly = cq.Assembly(name="Concept_only")
    for kind, name, p, d in shapes(0, 0, 122):
        colour = colours[kind]
        rgb = [i / 255 for i in bytes.fromhex(colour)]
        assembly.add(
            cq.Workplane("XY").box(*d).translate(p), name=name, color=cq.Color(*rgb)
        )
    f = HERE / "layout.step"
    assembly.export(str(f))
    f.write_text("\n".join(x.rstrip() for x in f.read_text().splitlines()) + "\n")
    solids = cq.importers.importStep(str(f)).solids().vals()
    assert len(solids) == len(list(shapes(0, 0, 122))) and all(
        s.isValid() for s in solids
    )
    print(len(solids), bounds())


if __name__ == "__main__":
    build()
