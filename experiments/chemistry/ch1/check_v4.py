"""Paired check of the faster skill: python3 -m experiments.chemistry.ch1.check_v4 SEED N OUT"""
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .adaptive import HeuristicV2
from .careful import careful, run_replicated
from .check_v3 import FAULTS
from .compare import summary
from .order import run
from .tune_v4 import build

METHODS = {
    "v3": careful(HeuristicV2),
    "v4": build("heuristic", dict(start=0.7, coarse=0.03, first=0.03, gain=3.0)),
    "pid_v4": build("pid", dict(start=0.8, coarse=0.03, first=0.05, gain=0.2)),
}
CONDITIONS = {"normal": ({}, 3), "slow_x4": ({"probe_lag": 4.0}, 1),
              "slow_x8": ({"probe_lag": 8.0}, 1), "wide_range": ({"sample_range": (0.04, 0.06)}, 1)}


def job(item):
    name, options, replicated, seed = item
    return (run_replicated if replicated else run)(seed, method=METHODS[name], **options)


if __name__ == "__main__":
    first, n, out = int(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
    groups = {f"{m}|{c}": (m, o, False, n * k) for c, (o, k) in CONDITIONS.items() for m in METHODS}
    groups |= {f"v4|{c}": ("v4", o, False, n // 2) for c, o in FAULTS.items()}
    groups |= {f"{m}|replicated": (m, {}, True, n // 2) for m in ("v3", "v4")}
    items = [(m, o, r, first + i) for m, o, r, k in groups.values() for i in range(k)]
    with ProcessPoolExecutor() as pool:
        rows = iter(list(pool.map(job, items, chunksize=5)))
    result = {g: summary([next(rows) for _ in range(v[3])]) for g, v in groups.items()}
    files = sorted(Path(__file__).parent.glob("*.py"))
    out.write_text(json.dumps({"first_seed": first, "n": n, "groups": result, "sha256": {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}, indent=1) + "\n")
    for name, r in result.items():
        print(name, r["orders"], r["correct"], r["false_release"], r["stopped"],
              r["median_error_pct"], r["max_error_pct"], r["mean_doses"], r["mean_sim_time_s"])
