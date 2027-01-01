"""Provisional neutral solids from the unloaded dry contact assembly, all dimensions in mm.

Run after scripts.pcr04_parts with CadQuery 2.8.0. Kinematic inserts have no holes
or fastener threads. Stop feet are structural additions to the collision surfaces.
"""

import argparse
import json
from pathlib import Path

import cadquery as cq

BASE = Path(__file__).resolve().parents[1] / "library/models/pcr-v4"


def block(p, h):
    return cq.Workplane("XY").box(*(v * 2 for v in h)).translate(tuple(p)).val()


def join(pieces):
    obj = pieces[0].fuse(*pieces[1:]).clean() if len(pieces) > 1 else pieces[0]
    if len(obj.Solids()) != 1 or not obj.isValid():
        raise ValueError(("not one solid", len(obj.Solids())))
    return obj


def design():
    data = json.loads((BASE / "shapes.json").read_text())
    head = {g["name"]: g for g in data["round"]}
    for name in ("palm", "jawL", "jawR"):
        group = [
            g
            for g in head.values()
            if (g["name"] == name if name == "palm" else g["parent"] == name)
        ]
        yield name, join([block(g["pos"], g["size"]) for g in group])
    for name in ("round", "back"):
        g = {v["name"]: v for v in data[name]}
        stem = g["stem"]
        solids = [block(stem["pos"], stem["size"])]
        x = stem["pos"][0] + stem["size"][0]
        z = stem["pos"][2] - stem["size"][2]
        r, h, _ = g["beak"]["size"]
        x0 = g["beak"]["pos"][0] + x - h
        solids += [cq.Solid.makeCylinder(r, 2 * h, (x0, 0, z), (1, 0, 0))]
        for u in (x0, x0 + 2 * h):
            solids.append(
                cq.Solid.makeSphere(r, (u, 0, z), angleDegrees1=-90, angleDegrees2=90)
            )
        if name == "back":
            b = g["back_rib"]
            solids.append(block([x + b["pos"][0], 0, z + b["pos"][2]], b["size"]))
        yield name, join(solids)
    for kind in ("ep15", "pcr200"):
        pieces = []
        geoms = data[kind]
        runner = next(g for g in geoms if g["name"] == "runner0")
        top = runner["pos"][2] + runner["size"][2]
        for g in geoms:
            p, h = g["pos"], g["size"]
            if g["name"] == "rim":
                shoulder = block(p, h)
                # Reference shoulder only; no assumed fastening to a production tube.
                bore = cq.Solid.makeCylinder(
                    5.4 * h[0] / 7.2, 2 * h[2] + 2, (0, 0, p[2] - h[2] - 1)
                )
                yield kind + "-collar", shoulder.cut(bore)
                continue
            pieces.append(block(p, h))
            if g["name"].startswith("socketEnd"):
                bottom = p[2] - h[2]
                pieces.append(
                    block([*p[:2], (top + bottom) / 2], [*h[:2], (bottom - top) / 2])
                )
        yield kind + "-cassette", join(pieces)


def run(check=False):
    out = []
    for name, solid in design():
        dest = BASE / (name + ".step")
        if not check:
            cq.exporters.export(solid, str(dest))
        reread = cq.importers.importStep(str(dest)).val()
        if (
            not reread.isValid()
            or len(reread.Solids()) != 1
            or abs(reread.Volume() - solid.Volume()) > 1e-4
        ):
            raise ValueError(name)
        b = reread.BoundingBox()
        out.append(
            dict(
                part=name,
                volume_mm3=round(reread.Volume(), 6),
                extent_mm=[round(v, 5) for v in (b.xlen, b.ylen, b.zlen)],
            )
        )
        print(name, out[-1]["extent_mm"])
    doc = json.dumps(out, indent=2) + "\n"
    if check:
        if (BASE / "solids.json").read_text() != doc:
            raise ValueError("STEP drift")
    else:
        (BASE / "solids.json").write_text(doc)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    run(parser.parse_args().check)
