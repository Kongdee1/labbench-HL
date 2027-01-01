"""Development only: 24 candidates each on normal, slow-probe and wide-range orders."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from .adaptive import PID, HeuristicV2
from .order import run
from .quick import quick

CONDITIONS = ({}, {"probe_lag": 4.0}, {"sample_range": (0.04, 0.06)})
GRIDS = {
    "heuristic": [dict(start=s, coarse=c, first=f, gain=g) for s, c, f, g in
                  product((0.65, 0.7, 0.8), (0.01, 0.03), (0.03, 0.06), (2.0, 3.0))],
    "pid": [dict(start=s, coarse=c, first=f, gain=g) for s, c, f, g in
            product((0.65, 0.7, 0.8), (0.01, 0.03), (0.05, 0.1), (0.2, 0.3))],
}


def build(name, o):
    if name == "heuristic":
        rule = lambda: HeuristicV2(0.85, o["first"], o["gain"], high=2.0)
    else:
        rule = lambda: PID(target=o["gain"], kp=0.2, ki=0.3, first_ml=o["first"], high=2.0)
    return quick(rule, start=o["start"], coarse=o["coarse"])


def job(item):
    name, options, condition, seed = item
    return run(seed, method=build(name, options), **condition)


def score(options, rows):
    errors = [abs(r["error"]) for r in rows if r["error"] is not None]
    return {"options": options, "orders": len(rows),
            "false_release": sum(r["false_release"] for r in rows),
            "correct": sum(r["correct"] for r in rows),
            "max_error_pct": round(100 * max(errors), 3) if errors else None,
            "mean_doses": round(sum(r["doses"] for r in rows) / len(rows), 1),
            "mean_time_s": round(sum(r["time_s"] for r in rows) / len(rows))}


if __name__ == "__main__":
    n = int(sys.argv[1])
    cells = [(name, o) for name, grid in GRIDS.items() for o in grid]
    items = [(name, o, c, s) for name, o in cells for c in CONDITIONS for s in range(1000, 1000 + n)]
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(job, items, chunksize=5))
    size, report = n * len(CONDITIONS), {}
    for name in GRIDS:
        report[name] = sorted((score(o, rows[i * size:(i + 1) * size])
                               for i, (m, o) in enumerate(cells) if m == name),
                              key=lambda r: (r["false_release"], -r["correct"], r["mean_time_s"]))
        print(name, *report[name][:6], report[name][-1], sep="\n  ")
    Path(__file__).with_name("tuning-v4.json").write_text(json.dumps(report, indent=1) + "\n")
