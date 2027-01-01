"""Development only: 18 candidates each for samples of 0.01-0.1 mol/L."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from .adaptive import PID
from .check_v4 import METHODS
from .order import run
from .tune_v4 import score
from .unknown import Seek, by_role, seek

CONDITIONS = ({"sample_range": (0.01, 0.1)}, {"sample_range": (0.01, 0.1), "probe_lag": 4.0})
GRIDS = {
    "seek": [dict(first_ml=f, fraction=r, growth=g) for f, r, g in
             product((0.05, 0.1), (0.55, 0.7, 0.85), (1.5, 2.0, 3.0))],
    "pid": [dict(first_ml=f, target=t, ki=i) for f, t, i in
            product((0.05, 0.1), (0.1, 0.2, 0.3), (0.2, 0.3, 0.5))],
}


def build(name, o):
    if name == "seek":
        rule = lambda: Seek(o["fraction"], o["growth"])
    else:
        rule = lambda: PID(target=o["target"], kp=0.2, ki=o["ki"], first_ml=o["first_ml"], high=2.0)
    return by_role(seek(rule, o["first_ml"]), METHODS["v4"])


def job(item):
    name, options, condition, seed = item
    return run(seed, method=build(name, options), **condition)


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
        print(name, *report[name][:5], report[name][-1], sep="\n  ")
    Path(__file__).with_name("tuning-v5.json").write_text(json.dumps(report, indent=1) + "\n")
