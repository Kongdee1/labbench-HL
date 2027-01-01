"""Paired stress check: python3 -m experiments.chemistry.ch1.stress SEED N OUT"""
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .adaptive import PID, HeuristicV2, method
from .compare import RULES, summary
from .order import FAULTS, run

V2 = {
    "fixed_0.02": RULES["fixed_0.02"],
    "pid_v2": method(lambda: PID(target=0.2, kp=0.2, ki=0.3, first_ml=0.1), "steepest"),
    "heuristic_v1": RULES["heuristic"],
    "heuristic_v2": method(lambda: HeuristicV2(fraction=0.85, first_share=0.06, growth=2.0), "steepest"),
}
CONDITIONS = {
    "normal": {},
    "mixed_formic_30pct": {"mixture": (0.3, 1.8e-4)},
    "mixed_weak_10pct_pka7.2": {"mixture": (0.1, 6.3e-8)},
    "slow_probe_x4": {"probe_lag": 4.0},
    "slow_probe_x8": {"probe_lag": 8.0},
}
SEVERITIES = (0.05, 0.1, 0.25)


def job(item):
    rule, options, seed = item
    return run(seed, method=V2[rule], **options)


if __name__ == "__main__":
    first, n, out = int(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
    groups = {f"{r}|{c}": (r, o) for c, o in CONDITIONS.items() for r in V2}
    groups |= {f"{r}|{f}_x{s}": (r, {"fault": f, "severity": s})
               for f in FAULTS for s in SEVERITIES for r in ("pid_v2", "heuristic_v2")}
    # Fault groups use the first half of the starts.
    counts = {g: n // 2 if "fault" in o else n for g, (_, o) in groups.items()}
    items = [(r, o, first + i) for g, (r, o) in groups.items() for i in range(counts[g])]
    with ProcessPoolExecutor() as pool:
        rows = iter(list(pool.map(job, items, chunksize=5)))
    result = {g: summary([next(rows) for _ in range(counts[g])]) for g in groups}
    files = sorted(Path(__file__).parent.glob("*.py"))
    out.write_text(json.dumps({"first_seed": first, "n": n, "groups": result, "sha256": {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}, indent=1) + "\n")
    for name, r in result.items():
        print(name, r["correct"], r["false_release"], r["stopped"], r["median_error_pct"],
              r["max_error_pct"], r["mean_doses"], r["mean_sim_time_s"])
