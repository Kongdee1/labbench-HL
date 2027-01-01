"""Paired unknown-concentration check: python3 -m experiments.chemistry.ch1.check_v5 SEED N OUT"""
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .check_v4 import METHODS as KNOWN
from .compare import summary
from .order import run
from .tune_v5 import CONDITIONS, build
from .unknown import Seek, by_role, seek

METHODS = {
    "seek": by_role(seek(lambda: Seek(0.85, 2.0, cautious=True), 0.1), KNOWN["v4"]),
    "pid": build("pid", {'first_ml': 0.1, 'target': 0.1, 'ki': 0.3}),
}
NAMES = ("unknown", "unknown_slow_x4")


def job(item):
    method, condition, seed = item
    return run(seed, method=METHODS[method], **CONDITIONS[condition])


if __name__ == "__main__":
    first, n, out = int(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
    groups = [(m, c) for c in range(len(CONDITIONS)) for m in METHODS]
    with ProcessPoolExecutor() as pool:
        rows = iter(list(pool.map(job, [(*g, first + i) for g in groups for i in range(n)], chunksize=5)))
    result = {f"{m}|{NAMES[c]}": summary([next(rows) for _ in range(n)]) for m, c in groups}
    files = sorted(Path(__file__).parent.glob("*.py"))
    out.write_text(json.dumps({"first_seed": first, "n": n, "groups": result, "sha256": {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}, indent=1) + "\n")
    for name, r in result.items():
        print(name, r["orders"], r["correct"], r["false_release"], r["stopped"],
              r["median_error_pct"], r["max_error_pct"], r["mean_doses"], r["mean_sim_time_s"])
