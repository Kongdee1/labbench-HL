"""Rebuild measured results and reduced-rate replay data for the offline viewer."""

import concurrent.futures as cf
import json
import os
import platform
import hashlib
import gzip
import base64
import subprocess
import numpy as np
import mujoco
from run import dynamic
from rig import HERE, LIB, A, P


def cases():
    drop = P["hub"]["alternativeDrop"]
    for id in ["gl100", "gl250", "gl500"]:
        for f in range(1, 6):
            yield dict(id=id, f=f)
            yield dict(id=id, f=f, drop=drop)
        for restart in ["H12", "B", "H23"]:
            yield dict(id=id, restart=restart)
        for block in [1, 2, 3]:
            yield dict(id=id, block=block, drop=drop)
        yield dict(id=id, gust=True, drop=drop)
        for h in [0, drop]:
            yield dict(id=id, dt=A["dt"] / 2, drop=h)
        yield dict(id=id, dt=A["dt"] / 2, drop=drop, block=1)
        yield dict(id=id, dt=A["dt"] / 2, drop=drop, gust=True)


def process(options):
    data = dynamic(**options)
    rows = data.pop("rows")
    # Integers: 0.1 ms ticks, joint positions in 1e-5 m or 1e-5 rad, unit quaternion scaled by 1e5.
    packed = []
    for row in rows:
        t, *values = row
        p = values[:29]
        packed.append(
            [
                round(t * 10000),
                *[round(v * 100000) for v in p],
                *[round(x * 100) for x in values[29:33]],
                values[33],
                round(values[34] * 100),
            ]
        )
    raw = json.dumps(packed, separators=(",", ":")).encode()
    binary = base64.b64encode(gzip.compress(raw, compresslevel=6, mtime=0)).decode()
    return data, binary


def main():
    reports, blobs = [], []
    files = [
        HERE / n
        for n in [
            "rig.py",
            "run.py",
            "routes.js",
            "collect.py",
            "sweep.py",
            "../v1/engine.js",
            "../v2/routes.js",
            "../v2/checks.json",
            "../v2/run.py",
            "../v2/sweep.json",
            "PROTOCOL.md",
        ]
    ] + [
        LIB / n
        for n in [
            "parts/v1.json",
            "instruments/v1.json",
            "contact-v2.json",
            "contact-v3.json",
        ]
    ]
    meta = dict(
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mujoco.__version__,
        node=subprocess.check_output(["node", "--version"], text=True).strip(),
        sha256={
            os.path.relpath(f, HERE): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in files
        },
    )
    baseline = json.loads((HERE / "../v2/checks.json").read_text())
    if (HERE / "run.py").read_bytes() != (HERE / "../v2/run.py").read_bytes():
        raise ValueError("v2 evaluator drift")
    with cf.ProcessPoolExecutor(max_workers=6) as pool:
        for i, (summary, blob) in enumerate(pool.map(process, cases())):
            print(
                i,
                summary["id"],
                summary["f"],
                summary["drop"],
                summary["restart"],
                summary["block"],
                summary["gust"],
                summary["stop"],
                summary["passed"],
                summary["peak"],
                flush=True,
            )
            for key in ("id", "f", "drop", "restart", "block", "gust", "dt"):
                if summary[key] != baseline["runs"][i][key]:
                    raise ValueError(f"pair {i} differs at {key}")
            reports.append(summary)
            blobs.append(blob)
    (HERE / "checks.json").write_text(
        json.dumps(dict(meta=meta, runs=reports), ensure_ascii=False, indent=2) + "\n"
    )
    (HERE / "traces.json").write_text(json.dumps(blobs) + "\n")


if __name__ == "__main__":
    main()
