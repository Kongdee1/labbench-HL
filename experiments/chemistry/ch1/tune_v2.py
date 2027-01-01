"""Development only: 18 candidates each, scored on normal plus slow-probe orders."""
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from .adaptive import PID, HeuristicV2, method
from .order import run

SEEDS, LAGS = range(1000, 1060), (1.0, 4.0)
GRIDS = {
    "pid": (PID, [dict(target=t, kp=p, ki=i, first_ml=0.1) for t, p, i in
                  product((0.15, 0.2, 0.3), (0.2, 0.4, 0.6), (0.3, 0.5))]),
    "heuristic_v2": (HeuristicV2, [dict(fraction=f, first_share=s, growth=g) for f, s, g in
                                   product((0.7, 0.85), (0.02, 0.04, 0.06), (1.5, 2.0, 3.0))]),
}


def score(job):
    name, options = job
    make = GRIDS[name][0]
    rows = [run(s, method=method(lambda: make(**options), "steepest"), probe_lag=lag)
            for lag in LAGS for s in SEEDS]
    errors = [abs(r["error"]) for r in rows if r["error"] is not None]
    return {"options": options, "false_release": sum(r["false_release"] for r in rows),
            "correct": sum(r["correct"] for r in rows), "orders": len(rows),
            "max_error_pct": round(100 * max(errors), 3) if errors else None,
            "mean_doses": round(sum(r["doses"] for r in rows) / len(rows), 2)}


if __name__ == "__main__":
    jobs = [(n, o) for n, (_, grid) in GRIDS.items() for o in grid]
    with ProcessPoolExecutor() as pool:
        scores = list(pool.map(score, jobs))
    report = {}
    for name in GRIDS:
        report[name] = sorted((r for j, r in zip(jobs, scores) if j[0] == name),
                              key=lambda r: (r["false_release"], -r["correct"], r["mean_doses"]))
        print(name, *report[name][:5], sep="\n  ")
    Path(__file__).with_name("tuning-v2.json").write_text(json.dumps(report, indent=1) + "\n")
