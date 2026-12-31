"""Publish the offline engineering viewer using the same poses as the STEP assembly."""

import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
from .assembly import HERE, PARTS, Cell, SLACK, SWEEP, OPEN


def clip(c, reverse=False):
    if c.ep:
        p = -SLACK if reverse else SLACK
        frames = [dict(approach=OPEN - i) for i in range(9)]
        frames += [dict(play=i * p / 6) for i in range(1, 7)]
        frames += [dict(play=p, angle=i) for i in range(1, int(SWEEP) + 1)]
        frames += [dict(angle=SWEEP, play=p * (1 - i / 6)) for i in range(1, 7)]
        frames += [dict(angle=SWEEP, approach=i) for i in range(1, 9)]
    elif c.screw:
        frames = [dict(spread=3 - i / 4) for i in range(13)]
        frames += [dict(angle=i * 6, rise=i * 8 / 120) for i in range(1, 121)]
        frames += [dict(angle=720, rise=8, lift=i / 2) for i in range(1, 33)]
    else:
        frames = [dict(lift=i / 2) for i in range(113)]
    return frames[::-1] if reverse else frames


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
