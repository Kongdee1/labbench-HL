"""Publish the offline engineering viewer using the same poses as the STEP assembly."""

import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
from ..v4.view import clip as original_clip
from .assembly import HERE, PARTS, Cell, sweep


def clip(c, reverse=False):
    return sweep(reverse) if c.ep else original_clip(c, reverse)


def model(n):
    c = Cell(n)
    parts = []
    for p in c.parts:
        v, f = p.shape.tessellate(0.08, 0.19)
        parts.append(
            dict(
                id=p.name,
                g=p.group,
                c=p.color,
                v=[round(float(z), 4) for a in v for z in a.toTuple()],
                f=[int(z) for tri in f for z in tri],
            )
        )
    animations = []
    for back in (False, True):
        frames = []
        for pose in clip(c, back):
            mats = {
                k: v[:3].round(7).ravel().tolist()
                for k, v in c.transforms(**pose).items()
                if k not in ("frame", "fixture", "keep_fixed")
            }
            frames.append([pose, mats])
        animations.append(frames)
    return dict(
        parts=parts,
        clips=animations,
        z=c.z,
        plate=c.plate,
        screw=c.screw,
        grid=c.p.get("grid"),
        pitch=c.p.get("pitch"),
    )


def build(deps, out):
    app = subprocess.check_output(
        [
            str(deps / ".bin/esbuild"),
            str(HERE / "viewer.js"),
            "--bundle",
            "--minify",
            "--legal-comments=none",
        ],
        env={**os.environ, "NODE_PATH": str(deps)},
        text=True,
    )
    app = "\n".join(line.rstrip() for line in app.split("\n"))
    data = {n: model(n) for n in PARTS}
    with (HERE / "actions.csv").open() as f:
        rows = list(csv.reader(f))[1:]
    page = (
        (HERE / "viewer.html")
        .read_text()
        .replace(
            "<!--license-->", "<!--" + (deps / "three/LICENSE").read_text() + "-->"
        )
    )
    out.write_text(
        page.replace("/*bundle*/", app).replace(
            "/*model*/",
            json.dumps([data, rows], ensure_ascii=False, separators=(",", ":")),
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("deps", type=Path)
    parser.add_argument("out", type=Path)
    a = parser.parse_args()
    build(a.deps.absolute(), a.out)
