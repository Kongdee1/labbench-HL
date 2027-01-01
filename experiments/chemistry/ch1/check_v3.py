"""Paired check of the response-aware skill: python3 -m experiments.chemistry.ch1.check_v3 SEED N OUT"""
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .careful import careful, run_replicated
from .compare import summary
from .order import run
from .stress import V2
from .tune_v3 import RULES

CONDITIONS = {"normal": {}, "slow_x4": {"probe_lag": 4.0}, "slow_x8": {"probe_lag": 8.0},
              "slow_x4_formic": {"probe_lag": 4.0, "mixture": (0.3, 1.8e-4)}}
FAULTS = {f"{f}_x{s}": {"fault": f, "severity": s} for f, s in
          (("probe_drift", 0.25), ("scale_bias", 0.25), ("undissolved", 0.05), ("leak", 0.1))}
ORDERS = {"normal": {}, "slow_x4": {"probe_lag": 4.0}, "acid_water": {"water_acid_mmol": 0.01},
          "acid_water_blank_ignored": {"water_acid_mmol": 0.01, "subtract_blank": False}}


def job(item):
    kind, rule, options, seed = item
    if kind == "v2":
        return run(seed, method=V2[f"{rule}_v2"], **options)
    runner = run if kind == "v3" else run_replicated
    return runner(seed, method=careful(RULES[rule]), **options)


if __name__ == "__main__":
    first, n, out = int(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
    groups = {f"{k}|{r}|{c}": (k, r, o, n) for c, o in CONDITIONS.items()
              for k in ("v2", "v3") for r in RULES}
    groups |= {f"v3|heuristic|{c}": ("v3", "heuristic", o, n // 2) for c, o in FAULTS.items()}
    groups |= {f"order3|heuristic|{c}": ("order3", "heuristic", o, n // 2) for c, o in ORDERS.items()}
    items = [(k, r, o, first + i) for k, r, o, m in groups.values() for i in range(m)]
    with ProcessPoolExecutor() as pool:
        rows = iter(list(pool.map(job, items, chunksize=2)))
    result = {g: summary([next(rows) for _ in range(v[3])]) for g, v in groups.items()}
    files = sorted(Path(__file__).parent.glob("*.py"))
    out.write_text(json.dumps({"first_seed": first, "n": n, "groups": result, "sha256": {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}, indent=1) + "\n")
    for name, r in result.items():
        print(name, r["orders"], r["correct"], r["false_release"], r["stopped"],
              r["median_error_pct"], r["max_error_pct"], r["mean_doses"], r["mean_sim_time_s"])
