"""Paired open check of frozen step rules: python3 -m experiments.chemistry.ch1.compare SEED N OUT"""
import hashlib
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .adaptive import PID, Heuristic, method
from .baseline import titrate
from .order import FAULTS, run

RULES = {
    "fixed_0.02": titrate,
    "pid_fast": method(lambda: PID(target=0.3, kp=0.4, ki=0.4, first_ml=0.15), "steepest"),
    "pid_precise": method(lambda: PID(target=0.2, kp=0.4, ki=0.4, first_ml=0.15), "steepest"),
    "heuristic": method(lambda: Heuristic(fraction=0.85, first_ml=0.3, after=0.1), "steepest"),
}


def job(item):
    rule, fault, seed = item
    return run(seed, fault=fault, method=RULES[rule])


def summary(rows):
    done = [r for r in rows if r["status"] == "done"]
    errors = sorted(abs(r["error"]) for r in done)
    mean = lambda key: round(sum(r[key] for r in done) / len(done), 1) if done else None
    at = lambda q: round(100 * errors[max(0, -(-len(errors) * q // 100) - 1)], 3) if errors else None
    return {"orders": len(rows), "correct": sum(r["correct"] for r in rows),
            "false_release": sum(r["false_release"] for r in rows),
            "stopped": dict(Counter(r["reason"] for r in rows if r["reason"])),
            "median_error_pct": at(50), "p95_error_pct": at(95), "max_error_pct": at(100),
            "mean_doses": mean("doses"), "mean_sim_time_s": mean("time_s")}


if __name__ == "__main__":
    first, n, out = int(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
    groups = [(r, None) for r in RULES] + [(r, f) for r in RULES if r != "fixed_0.02" for f in FAULTS]
    items = [(r, f, s) for r, f in groups for s in range(first, first + n)]
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(job, items, chunksize=10))
    result = {f"{r}|{f or 'normal'}": summary(rows[i * n:(i + 1) * n]) for i, (r, f) in enumerate(groups)}
    files = sorted(Path(__file__).parent.glob("*.py"))
    report = {"first_seed": first, "n": n, "groups": result,
              "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
    out.write_text(json.dumps(report, indent=1) + "\n")
    for name, row in result.items():
        print(name, row)
