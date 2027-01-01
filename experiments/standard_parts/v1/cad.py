"""Nominal interference review, mm. Not manufacturing drawings. Requires CadQuery 2.8."""

import json
import hashlib
import cadquery as cq
from experiments.contact.v4.assembly import box, cylinder
from experiments.contact.v5.assembly import blade
from .cell import CONFIG, G, TOOLS, HERE, HIGH, LOW, offset

CAD = CONFIG.with_name("bench-v1-cad.json")
info = json.loads(CAD.read_text())
D = info["drawing_mm"]
B = info["assumptions_mm"]


def back():
    x, y, h = B["blank"]
    plate = box(0, 0, h / 2, x, y, h)
    for sign in (-1, 1):
        plate = plate.cut(
            cylinder(
                B["back_clearance"] / 2,
                -1,
                h + 2,
                sign * D["back_pitch"] / 2,
                sign * D["back_offset"],
            )
        )
    return plate


def finger(kind):
    """Right finger. The other is rotated by 180 degrees about the workcell Z axis."""
    h = G["length_mm"]
    t = B["ear_thickness"]
    x0 = offset / 2
    lane = D["jaw_lane_pitch"] / 2
    slider = -(D["closed_span"] - D["jaw_width"]) / 2
    if kind == "flat":
        a, b = TOOLS[kind]["section_mm"]
        body = box(x0 + a / 2, 0, (h - t) / 2, a, b, h - t)
    else:
        a, b = TOOLS[kind]["stem_mm"]
        p, w, k = TOOLS[kind]["pad_mm"]
        body = box(x0 + p + a / 2, 0, (h - t) / 2, a, b, h - t).fuse(
            box(x0 + p / 2, 0, k / 2, p, w, k)
        )
    # End the straight finger below the crossing ears. Recess screw heads from below.
    ear = box(-5, lane, h - t / 2, 36, 11, t)
    bridge = box(x0 + 5.5, 4, h - t / 2, 11, 14, t)
    # At 4 and 6 mm gap the unrelieved shoulder touched the opposite ear.
    relief = B["shoulder_relief"]
    body = body.cut(box(8, -12, h - t, 20, 16, 2 * relief))
    part = body.fuse(ear, bridge).clean()
    for sign in (-1, 1):
        x = slider + sign * D["jaw_pitch"] / 2
        part = part.cut(cylinder(B["ear_clearance"] / 2, h - t - 1, t + 2, x, lane))
        part = part.cut(
            cylinder(
                B["recess_diameter"] / 2, h - t - 1, B["recess_depth"] + 1, x, lane
            )
        )
    return part.clean()


def pin():
    p = TOOLS["pin"]
    x, y = p["section_mm"]
    return (
        cq.Workplane("XY")
        .box(x, y, p["length_mm"], centered=(True, True, False))
        .faces("<Z")
        .edges()
        .chamfer(p["chamfer_mm"])
        .val()
    )


def build():
    folder = HERE / "cad"
    folder.mkdir(exist_ok=True)
    parts = dict(
        flat=finger("flat"), step=finger("step"), back=back(), pin=pin(), blade=blade()
    )
    record = dict(
        cadquery=cq.__version__,
        sources={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (CAD, CONFIG)
        },
        parts={},
        clearance_mm={},
        sweep={},
    )
    for name, shape in parts.items():
        assert shape.isValid() and len(shape.Solids()) == 1
        file = folder / f"{name}.step"
        cq.exporters.export(shape, str(file))
        file.write_text(
            "\n".join(line.rstrip() for line in file.read_text().splitlines()) + "\n"
        )
        restored = cq.importers.importStep(str(file)).val()
        assert restored.isValid() and abs(restored.Volume() - shape.Volume()) < 1e-4
        b = shape.BoundingBox()
        record["parts"][name] = dict(
            size_mm=[round(v, 3) for v in (b.xlen, b.ylen, b.zlen)],
            volume_mm3=round(shape.Volume(), 3),
        )
    for name in ("flat", "step"):
        tests = {}
        for gap in (offset, LOW[3], 35, 70, 91.5, HIGH[3], offset + G["stroke_mm"]):
            right = parts[name].translate(((gap - offset) / 2, 0, 0))
            left = right.rotate((0, 0, 0), (0, 0, 1), 180)
            distance = right.distance(left)
            assert distance > 0 and right.intersect(left).Volume() < 1e-7
            tests[str(gap)] = round(distance, 4)
        record["clearance_mm"][name] = tests
        # Each rigid pair translates by one gap increment relative to itself.
        # Every intermediate position is within 0.5 mm of an integer sample.
        distances = []
        for i in range(G["stroke_mm"] + 1):
            right = parts[name].translate((i / 2, 0, 0))
            distances.append(right.distance(right.rotate((0, 0, 0), (0, 0, 1), 180)))
        lower = min(distances) - 0.5
        assert lower > 0
        record["sweep"][name] = dict(samples=len(distances), lower_mm=round(lower, 5))
    (folder / "checks.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    build()
