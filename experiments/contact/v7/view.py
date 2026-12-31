"""Offline 3D replay from CAD meshes and actual cycle records."""

import json
import os
from pathlib import Path
import subprocess
import sys

from .assembly import components
from .model import Leaf, HERE, SPAN, H, CFG
from .cycle import Cycle
from .run import grid


def playback(spring, rest, seat):
    case = ((0.5, 0.5, 0.5), 20, rest, 0.25)
    index = grid().index(case)
    if seat == 60:
        index = 13 * 10 + 3 * 2
    trace = []
    outcome = Cycle(case, Leaf() if spring else None, CFG["seed"] + index, trace).run(
        seat
    )
    key = {0, len(trace) - 1}
    for i, frame in enumerate(trace):
        if i and frame[0] != trace[i - 1][0]:
            key.update([i - 1, i])
        if i % (2 if frame[0] in ("clear", "leave", "return", "release") else 6) == 0:
            key.add(i)
    key.add(max(range(len(trace)), key=lambda j: trace[j][5]))
    key.add(max(range(len(trace)), key=lambda j: trace[j][6]))
    frames = [
        [i, s, *[round(v, 4) for v in vals]]
        for i in sorted(key)
        for s, *vals in [trace[i]]
    ]
    return dict(result=outcome, frames=frames)


def build(deps):
    parts = {}
    for name, (s, color) in components().items():
        v, f = s.tessellate(0.03, 0.13)
        parts[name] = dict(
            color="#" + color,
            v=[round(float(n), 5) for p in v for n in p.toTuple()],
            f=[int(i) for t in f for i in t],
        )
    clips = {
        str(i) + str(rest) + str(seat): playback(i, rest, seat)
        for i in (0, 1)
        for rest, seat in [(75, 27), (100, 27), (125, 27), (75, 60)]
    }
    data = dict(
        parts=parts, clips=clips, hinge=H, bead=Leaf().xyz, span=SPAN, dt=CFG["dt_s"]
    )
    js = subprocess.check_output(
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
    page = (
        (HERE / "viewer.html")
        .read_text()
        .replace("/*data*/", json.dumps(data, separators=(",", ":")))
    )
    page = page.replace("/*app*/", js).replace(
        "<!--license-->", "<!--" + (deps / "three/LICENSE").read_text() + "-->"
    )
    (HERE / "index.html").write_text(
        "\n".join(s.rstrip() for s in page.splitlines()) + "\n"
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]).absolute())
