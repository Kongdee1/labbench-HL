"""Audit a single paired T02 split offline. No policy or simulator imports."""

import argparse
import csv
import math
import re
from itertools import combinations, product
from pathlib import Path
from statistics import fmean
from typing import NamedTuple


GROUPS = ("reference", "angle", "fit", "sensor", "combined", "square", "stress")
FIELDS = set(
    "version group seed success reason attempts steps seconds retry blocked "
    "peak_z_n best_mm error_at_hold first_peak_mm trace_sha256".split()
)


class Outcome(NamedTuple):
    success: int
    violation: bool
    retry: int
    seconds: float
    peak: float


def outcome(row):
    """Check the DockV2 result contract. The CSV alone can only check hash syntax."""
    if any(row[k] not in ("0", "1") for k in ("success", "retry", "blocked")):
        raise ValueError("invalid flag")
    ok, reason = int(row["success"]), row["reason"]
    if not reason or reason != reason.strip() or ok != (reason == "ok"):
        raise ValueError("inconsistent outcome")
    attempts, retry = int(row["attempts"]), int(row["retry"])
    if attempts < ok or retry != (attempts > 1):
        raise ValueError("inconsistent attempts")
    steps, seconds = int(row["steps"]), float(row["seconds"])
    if not 0 <= steps <= 1500 or seconds != steps / 50:
        raise ValueError("invalid time")
    peak = float(row["peak_z_n"])
    if not math.isfinite(peak) or peak < 0:
        raise ValueError("invalid peak_z_n")
    if not re.fullmatch("[0-9a-fA-F]{64}", row["trace_sha256"]):
        raise ValueError("invalid trace_sha256")
    return Outcome(ok, reason not in ("ok", "incomplete"), retry, seconds, peak)


def read_scores(path, versions, n):
    if n < 1:
        raise ValueError("n must be positive")
    scores = {key: {} for key in product(versions, GROUPS)}
    with path.open(newline="", encoding="utf-8") as stream:
        rows = csv.DictReader(stream, strict=True)
        header = rows.fieldnames or []
        if not FIELDS.issubset(header) or len(header) != len(set(header)):
            raise ValueError("missing or duplicate columns")
        for row in rows:
            try:
                if None in row or None in row.values():
                    raise ValueError("wrong column count")
                key = row["version"], row["group"]
                if key not in scores:
                    raise ValueError(f"unexpected version or group {key}")
                seed = int(row["seed"])
                if seed < 0 or seed in scores[key]:
                    raise ValueError("invalid or duplicate seed")
                scores[key][seed] = outcome(row)
            except ValueError as exc:
                raise ValueError(f"line {rows.line_num}: {exc}") from exc
    starts = next(iter(scores.values())).keys()
    for key, trials in scores.items():
        if len(trials) != n or trials.keys() != starts:
            raise ValueError(f"incomplete or unpaired starts for {key}")
    return scores


def wilson(k, n):
    """Two-sided 95% Wilson score interval for one group's success probability."""
    z = 1.959963984540054
    center = k + z**2 / 2
    radius = z * math.sqrt(k * (1 - k / n) + z**2 / 4)
    return (center - radius) / (n + z**2), (center + radius) / (n + z**2)


def mcnemar(wins, losses):
    """Exact two-sided probability, conditional on the discordant pairs."""
    d = wins + losses
    tail = sum(math.comb(d, i) for i in range(min(wins, losses) + 1))
    return min(1.0, 2 * tail / 2**d)


def summarize(trials):
    n = len(trials)
    k = sum(t.success for t in trials)
    low, high = wilson(k, n)
    return dict(
        n=n, successes=k, rate=k / n, wilson_low=low, wilson_high=high,
        pass_99=int(100 * k >= 99 * n),
        violations=sum(t.violation for t in trials),
        retries=sum(t.retry for t in trials),
        mean_seconds=fmean(t.seconds for t in trials),
        peak_z_n=max(t.peak for t in trials),
    )


def paired(first, second):
    """Positive differences favor the first arm. Match by seed, never file order."""
    a = {s for s, t in first.items() if t.success}
    b = {s for s, t in second.items() if t.success}
    n = len(first)
    wins, losses = len(a - b), len(b - a)
    return dict(
        n=n, wins=wins, losses=losses,
        both_ok=len(a & b), both_failed=n - len(a | b),
        concordant=n - wins - losses, delta_pp=100 * (wins - losses) / n,
        mcnemar_p=mcnemar(wins, losses),
    )


def write(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--a", required=True, choices=["h0"])
    parser.add_argument("--b", required=True, choices=["h0", "b1", "b2", "b3", "b4"])
    parser.add_argument("--c", required=True, choices=["h0", "h1", "h2", "h3", "h4"])
    parser.add_argument("--n", required=True, type=int)
    args = parser.parse_args(argv)
    arms = dict(A=args.a, B=args.b, C=args.c)
    scores = read_scores(args.scores, dict.fromkeys(arms.values()), args.n)
    summary, comparisons = [], []
    for group in GROUPS:
        trials = {a: scores[v, group] for a, v in arms.items()}
        for arm, version in arms.items():
            stats = summarize(trials[arm].values())
            summary.append(dict(arm=arm, version=version, group=group, **stats))
        for other, arm in combinations(arms, 2):
            stats = paired(trials[arm], trials[other])
            comparisons.append(dict(arm=arm, other=other, group=group, **stats))
    args.output.mkdir(parents=True, exist_ok=False)
    write(args.output / "summary.csv", summary)
    write(args.output / "paired.csv", comparisons)


if __name__ == "__main__":
    main()
