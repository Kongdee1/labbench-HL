"""Second serial dispatch. Keep initial controls, failure rows and draw intact."""

from math import dist
from pathlib import Path
from unittest.mock import patch
import random
import sys
import json
import gzip
from concurrent.futures import ProcessPoolExecutor

from experiments.arm_tasks.v1.flow import arm
from . import study as first
from .study import HERE, st, base, marked

FILES = [
    *first.FILES,
    HERE / "recheck.py",
    HERE / "RECHECK.md",
    HERE / "validation/summary.json",
]
original = arm.route


def softer(back, measured, q):
    for b, refs, gap, hold in original(back, measured, q):
        # Half-gap in metres. Rescale only closure, preserving all waypoints.
        yield b, refs, 0.029 - (0.029 - gap) * 25 / 27, hold


def home(stages):
    xy = marked.orders.pick_home(stages["scan"]["frames"])
    leg = stages["return"]
    dest = leg["dest"]
    return (
        leg["ok"]
        and xy is not None
        and dest in (0, 2)
        and dist(xy, arm.SITES[dest][:2]) < 50
        and leg["events"][-1]["event"] == "rest"
        and leg["events"][-1]["error_mm"] <= 3
    )


def jobs(regression):
    if regression:
        return [r["job"] for r in json.loads(FILES[-1].read_text()) if not r["ok"]]
    rng = random.Random("".join(map(base.digest, FILES)))
    return [
        list(j[:5]) + rng.sample(range(1000000, 2000000000), 3) for j in first.jobs()
    ]


def run(job):
    with patch.object(arm, "route", softer):
        return dispatch(job)


def dispatch(job):
    name, wire, layout, group, mode, a, b, c = job
    expected = "P1" if layout == "door_block" else "liquid" if mode != "normal" else ""
    stages = {}
    p = stages["P0"] = marked.run(("marked", "P0", name, wire, a))
    end = p["result"]["log"][-1]
    stop = "P0"
    if (
        p["ok"]
        and end["closed"]
        and end["box_at"] == "home"
        and end["part_at"] == "rack"
    ):
        q = stages["P1"] = marked.run(("marked", "P1", "box", layout, b))
        stop = "P1"
        if q["ok"] and q["result"]["closed"] and home(q["result"]["stages"]):
            r = stages["liquid"] = st.worker((group, mode, 0.002, c))
            stop = "" if r["ok"] and r["closed"] else "liquid"
    closed = not stop
    return dict(
        job=job,
        stages=stages,
        closed=closed,
        stop=stop,
        ok=stop == expected and all(x["ok"] for x in stages.values()),
    )


def main(dest, regression):
    inputs = st.inputs()
    if inputs != json.loads(st.FREEZE.read_text())["inputs"] or base.git(
        "status", "--porcelain", "--", *inputs["files"], *map(str, FILES)
    ):
        raise ValueError("unfrozen inputs")
    dest.mkdir(parents=True, exist_ok=False)
    base.write(
        dest / "meta.json",
        dict(
            jobs=jobs(regression),
            regression=regression,
            inputs=inputs,
            extra={str(p.relative_to(st.ROOT)): base.digest(p) for p in FILES},
            commit=base.git("rev-parse", "HEAD"),
        ),
    )
    summary = []
    with (
        ProcessPoolExecutor(6) as pool,
        (dest / "rows.jsonl.gz").open("xb") as f,
        gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as gz,
    ):
        for row in pool.map(run, jobs(regression)):
            gz.write(
                (json.dumps(row, allow_nan=False, ensure_ascii=False) + "\n").encode()
            )
            summary.append({k: v for k, v in row.items() if k != "stages"})
            print(len(summary), summary[-1], flush=True)
    base.write(dest / "summary.json", summary)


if __name__ == "__main__":
    main(Path(sys.argv[1]), "--regression" in sys.argv)
