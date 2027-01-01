"""Select only on the registered eight public starts using end-of-order errors."""

from statistics import mean
from concurrent.futures import ProcessPoolExecutor
from ..v2.jobs import execute, record
from ..v2.run import stats
from .channel import channel

DEV = 52000
TARGETS = (150, 200, 350, 420)
# Warm start, two versions of a noise band, then nine affine corrections.
GRID = [(0, 1, 0), (0.04, 1, 0), (0.08, 1, 0)] + [
    (0.08, gain, offset) for gain in (0.85, 0.9, 0.95) for offset in (0.02, 0.04, 0.06)
]


def run_candidate(tuning):
    rows = []
    with channel(tuning) as step:
        for seed in range(DEV, DEV + 8):
            for target in TARGETS:
                for m in [1, 2]:
                    result = execute(step, "volume", seed, target=target, multiplier=m)
                    row = record(result, kind="normal" if m == 1 else "double")
                    if row["error_ul"] is None or (
                        not row["ok"] and row["stop"] != "VOL07"
                    ):
                        raise ValueError((tuning, row))
                    rows.append(row)
    metrics = stats(rows)
    return dict(
        tuning=tuning,
        normal=metrics["normal"],
        double=metrics["double"],
        mae_ul=mean(abs(r["error_ul"]) for r in rows),
        orders=rows,
    )


def search():
    with ProcessPoolExecutor(max_workers=4) as pool:
        base, *candidates = list(pool.map(run_candidate, [None, *GRID]))

    def rank(item):
        normal, double = item["normal"], item["double"]
        return (
            normal["n"] + double["n"] - normal["passed"] - double["passed"],
            max(0, normal["p95_abs_ul"] - base["normal"]["p95_abs_ul"]),
            normal["p95_abs_ul"] + double["p95_abs_ul"],
            item["mae_ul"],
        )

    for item in [base, *candidates]:
        item["rank"] = rank(item)
    best = min(candidates, key=rank)
    return dict(versions=[base, *candidates], chosen=best["tuning"])
