"""Development only: waiting window for both step rules, slow probes included."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .adaptive import PID, HeuristicV2
from .careful import careful
from .compare import summary
from .order import run

RULES = {"pid": lambda: PID(target=0.2, kp=0.2, ki=0.3, first_ml=0.1), "heuristic": HeuristicV2}
WINDOWS, LAGS = (0.5, 1.0, 1.5), (1.0, 4.0, 8.0)


def job(item):
    rule, window, lag, seed = item
    return run(seed, method=careful(RULES[rule], windows=window), probe_lag=lag)


if __name__ == "__main__":
    n = int(sys.argv[1])
    groups = [(r, w, lag) for r in RULES for w in WINDOWS for lag in LAGS]
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(job, [(*g, s) for g in groups for s in range(1000, 1000 + n)], chunksize=2))
    report = {"|".join(map(str, g)): summary(rows[i * n:(i + 1) * n]) for i, g in enumerate(groups)}
    Path(__file__).with_name("tuning-v3.json").write_text(json.dumps(report, indent=1) + "\n")
    for name, r in report.items():
        print(name, r["correct"], r["false_release"], r["stopped"], r["median_error_pct"],
              r["max_error_pct"], r["mean_doses"], r["mean_sim_time_s"])
