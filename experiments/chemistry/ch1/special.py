"""Special cases through the full skill order: python3 -m experiments.chemistry.ch1.special SEED N OUT [CASE ...]"""
import hashlib
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from skills.titration_order import TitrationBench, TitrationOrder, run_titration

ORDER = TitrationOrder("CH1-special", ("s1",), weaker_acid_excluded_by="sim")
CASES = {
    "unknown_0.01_to_0.1": {},
    "slow_probe_x4": {"probe_lag": 4.0},
    "slow_probe_x8": {"probe_lag": 8.0},
    "strong_acid": {"mixture": ((1.0, 1e3),)},
    "half_strong_acid": {"mixture": ((0.5, 1e3),)},
    "weak_acid_pka7.2_10pct": {"mixture": ((0.1, 6.3e-8),)},
    "weak_acid_pka7.2_50pct": {"mixture": ((0.5, 6.3e-8),)},
    "weak_acid_pka9.2_20pct": {"mixture": ((0.2, 6.3e-10),)},
    "weak_acid_pka9.2_5pct": {"mixture": ((0.05, 6.3e-10),)},
    "weak_acid_pka9.2_2pct": {"mixture": ((0.02, 6.3e-10),)},
    "weak_acid_pka9.2_2pct_dilute": {"mixture": ((0.02, 6.3e-10),), "truth": {"s1": 0.01}},
    "weak_acid_pka9.2_1pct": {"mixture": ((0.01, 6.3e-10),)},
    "weak_acid_pka9.2_1pct_dilute": {"mixture": ((0.01, 6.3e-10),), "truth": {"s1": 0.01}},
    "weak_acid_pka8.5_2pct": {"mixture": ((0.02, 3.2e-9),)},
    "weak_acid_pka10_2pct": {"mixture": ((0.02, 1e-10),)},
    "weak_acid_pka11_5pct": {"mixture": ((0.05, 1e-11),)},
    "too_dilute_0.003": {"truth": {"s1": 0.003}},
    "too_strong_0.2": {"truth": {"s1": 0.2}},
    "no_acid": {"truth": {"s1": 1e-6}},
    "range_edge_0.01": {"truth": {"s1": 0.01}},
    **{f"fault_{f}_sample_only": {"faults": (f,), "target": "s1"} for f in
       ("probe_drift", "scale_bias", "leak", "probe_stuck", "pump_stall", "probe_spikes")},
    "fault_undissolved": {"faults": ("undissolved",)},
    **{f"fault_{f}": {"faults": (f,)} for f in
       ("swapped_vessel", "scales_disagree", "base_expired", "control_wrong",
        "feeder_empty", "feeder_runaway", "probe_fouled")},
}


# Cases that can release a value get the full N; the others get a quarter of it.
RELEASING = ("unknown_0.01_to_0.1", "slow_probe_x4", "strong_acid", "half_strong_acid",
             "weak_acid_pka7.2_10pct", "weak_acid_pka9.2_5pct", "weak_acid_pka9.2_2pct",
             "weak_acid_pka9.2_2pct_dilute", "weak_acid_pka9.2_1pct", "weak_acid_pka9.2_1pct_dilute",
             "weak_acid_pka8.5_2pct", "weak_acid_pka10_2pct", "weak_acid_pka11_5pct",
             "range_edge_0.01", "fault_probe_spikes_sample_only")


def job(item):
    case, seed = item
    bench = TitrationBench(ORDER, seed, **CASES[case])
    run = run_titration(ORDER, bench)
    value = run.values.get("s1")
    return run.status, run.reason, None if value is None else value / bench.truth["s1"] - 1


def size(case, n):
    return n if case in RELEASING else max(1, n // 4)


if __name__ == "__main__":
    chosen = sys.argv[4:] or list(CASES)
    first, n, out = int(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
    with ProcessPoolExecutor() as pool:
        rows = iter(list(pool.map(job, [(c, s) for c in chosen for s in range(first, first + size(c, n))], chunksize=2)))
    result = {}
    for case in chosen:
        got = [next(rows) for _ in range(size(case, n))]
        errors = [abs(e) for _, _, e in got if e is not None]
        result[case] = {"orders": len(got), "correct": sum(e <= 0.01 for e in errors),
                        "false_release": sum(e > 0.01 for e in errors),
                        "withheld": dict(Counter(f"{s}:{r.split(':')[-1]}" for s, r, e in got if e is None)),
                        "max_error_pct": round(100 * max(errors), 3) if errors else None}
        print(case, *result[case].values())
    root = Path(__file__).resolve().parents[3]
    files = sorted(Path(__file__).parent.glob("*.py")) + sorted((root / "skills").glob("*.py"))
    out.write_text(json.dumps({"first_seed": first, "n": n, "cases": result, "sha256": {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}},
        indent=1, ensure_ascii=False) + "\n")
