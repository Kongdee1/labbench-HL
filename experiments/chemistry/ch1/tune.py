"""Development only: equal 48-candidate grids, each rule tried with both endpoint methods."""
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from .adaptive import PID, Heuristic, method
from .order import run

SEEDS = range(1000, 1040)
GRIDS = {
    "pid": (PID, [dict(target=t, kp=p, ki=i, first_ml=f) for t, p, i, f in
                  product((0.1, 0.2, 0.3), (0.0, 0.4), (0.4, 0.8), (0.05, 0.15))]),
    "heuristic": (Heuristic, [dict(fraction=r, first_ml=f, after=a) for r, f, a in
                              product((0.4, 0.55, 0.7, 0.85), (0.1, 0.3), (0.03, 0.06, 0.1))]),
}


def score(job):
    name, options, endpoint = job
    make = GRIDS[name][0]
    rows = [run(s, method=method(lambda: make(**options), endpoint)) for s in SEEDS]
    errors = [abs(r["error"]) for r in rows if r["error"] is not None]
    return {"options": options, "endpoint": endpoint, "false_release": sum(r["false_release"] for r in rows),
            "correct": sum(r["correct"] for r in rows),
            "max_error_pct": round(100 * max(errors), 3) if errors else None,
            "mean_doses": round(sum(r["doses"] for r in rows) / len(rows), 2)}


if __name__ == "__main__":
    report = {}
    jobs = [(n, o, e) for n, (_, grid) in GRIDS.items() for o in grid for e in ("fit", "steepest")]
    with ProcessPoolExecutor() as pool:
        scores = list(pool.map(score, jobs))
    for name in GRIDS:
        # Order of preference: no false release, most correct, fewest additions.
        report[name] = sorted((r for j, r in zip(jobs, scores) if j[0] == name),
                              key=lambda r: (r["false_release"], -r["correct"], r["mean_doses"]))
        print(name, *report[name][:5], sep="\n  ")
    Path(__file__).with_name("tuning.json").write_text(json.dumps(report, indent=1) + "\n")
