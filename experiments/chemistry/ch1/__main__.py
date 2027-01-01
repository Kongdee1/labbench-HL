"""python3 -m experiments.chemistry.ch1 [--n 50] [--first-seed 1000] [--out FILE]"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from .order import FAULTS, run


def summarise(rows):
    errors = sorted(abs(r["error"]) for r in rows if r["error"] is not None)
    done = [r for r in rows if r["status"] == "done"]
    mean = lambda key: round(sum(r[key] for r in done) / len(done), 1) if done else None
    return {"orders": len(rows), "correct": sum(r["correct"] for r in rows),
            "false_release": sum(r["false_release"] for r in rows),
            "stopped": dict(Counter(r["reason"] for r in rows if r["reason"])),
            "max_abs_error_pct": round(100 * errors[-1], 3) if errors else None,
            "mean_doses": mean("doses"), "mean_sim_time_s": mean("time_s")}


parser = argparse.ArgumentParser()
parser.add_argument("--n", type=int, default=50)
parser.add_argument("--first-seed", type=int, default=1000)
parser.add_argument("--out", type=Path)
args = parser.parse_args()
if args.n < 1:
    parser.error("--n must be at least 1")
seeds = range(args.first_seed, args.first_seed + args.n)
groups = {f"normal_step_{s}": [run(i, s) for i in seeds] for s in (0.02, 0.05, 0.1)}
groups |= {f"fault_{f}": [run(i, 0.02, f) for i in seeds] for f in FAULTS}
here = Path(__file__).parent
report = {"kind": "development", "first_seed": args.first_seed, "n": args.n,
          "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(here.glob("*.py"))},
          "groups": {k: summarise(v) for k, v in groups.items()}}
text = json.dumps(report, indent=2, ensure_ascii=False)
if args.out:
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text + "\n")
print(text)
