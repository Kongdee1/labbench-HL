"""Make reproducible tables from audited DH1 reports. Trials, not legs, are the sample unit."""

import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
from statistics import NormalDist

import numpy as np

from .run import D, checksum, require
from .physics import sample


def interval(k, n, level=0.95):
    z = NormalDist().inv_cdf((1 + level) / 2)
    p = k / n
    mid = p + z * z / (2 * n)
    radius = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5
    return tuple((mid + s * radius) / (1 + z * z / n) for s in (-1, 1))


def table(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def load(base, root, batch, name, archive):
    phase = (
        "validation"
        if batch == "validation"
        else ("baseline" if name == "fixed" else "development")
    )
    path = base / "archive" / phase / f"{batch}-{name}.json.gz"
    if archive:
        data = (root / phase / f"dh1-{batch}" / name / "report.json").read_bytes()
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as f:
            f.write(gzip.compress(data, mtime=0))
    report = json.loads(gzip.decompress(path.read_bytes()))
    lock = base / (batch + "-lock.json")
    seeds = base / ("validation.json" if phase == "validation" else "dev.json")
    require(
        report["lock"] == checksum(lock) and report["sample"] == checksum(seeds), path
    )
    policy_hash = json.loads(lock.read_text())["hashes"][
        f"policies/dry_handoff/{name}.py"
    ]
    trials = report["trials"]
    for (key, case), r in zip(
        json.loads(seeds.read_text()).items(), trials, strict=True
    ):
        require(key == r["case_id"] and r["sha256"] == policy_hash, key)
        require(all(r[k] == v for k, v in case.items()), key)
        r["group_id"] = key.split("-")[0]
    return trials


def stats(batch, name, label, rows):
    n = len(rows)
    success = sum(r["ok"] for r in rows)
    low, high = interval(success, n)
    legs = [leg for r in rows for leg in r["legs"]]
    first = [r["legs"][0] for r in rows if r["legs"][0]["expected"] == "done"]
    returns = [r["legs"][1] for r in rows if len(r["legs"]) == 2]
    passed = [r for r in rows if r["ok"] and len(r["legs"]) == 2]
    times = [sum(leg["duration_s"] for leg in r["legs"]) for r in passed]
    errors = [leg["final_mm"] for r in passed for leg in r["legs"]]

    def rate(items):
        return f"{sum(leg['ok'] for leg in items)}/{len(items)}" if items else ""

    reasons = Counter()
    for r in rows:
        if not r["ok"]:
            t = r["legs"][-1]
            reasons["protocol" if t["status"] == "protocol" else t["reason"]] += 1
    return dict(
        batch=batch,
        policy=name,
        group=label,
        passed=success,
        n=n,
        low95_pct=max(0.0, round(100 * low, 2)),
        high95_pct=round(100 * high, 2),
        first=rate(first),
        retrieval=rate(returns),
        AB=rate([leg for leg in first + returns if leg["direction"] == "AB"]),
        BA=rate([leg for leg in first + returns if leg["direction"] == "BA"]),
        failures=json.dumps(reasons, sort_keys=True),
        wrong_contacts=sum(leg["wrong"] for leg in legs),
        drops=sum(leg["dropped"] for leg in legs),
        collisions=sum(leg["collision"] for leg in legs),
        timeouts=sum(leg["status"] == "timeout" for leg in legs),
        duration_median_s=round(float(np.median(times)), 3) if times else "",
        duration_p95_s=round(float(np.quantile(times, 0.95)), 3) if times else "",
        endpoint_p95_mm=round(float(np.quantile(errors, 0.95)), 3) if errors else "",
        endpoint_max_mm=max(errors, default=""),
        moves=sum(leg["moves"] for leg in legs),
    )


def group(trials, label):
    groups = {"main": {"nominal", "mechanical", "vision"}}.get(label, {label})
    return [r for r in trials if r["group_id"] in groups]


def compare(label, new, old):
    rows = list(zip(group(new, label), group(old, label), strict=True))
    for a, b in rows:
        require(a["seed"] == b["seed"] and a["case_id"] == b["case_id"], label)
    n = len(rows)
    wins = sum(a["ok"] and not b["ok"] for a, b in rows)
    losses = sum(b["ok"] and not a["ok"] for a, b in rows)
    win_ci, loss_ci = interval(wins, n, 0.975), interval(losses, n, 0.975)
    return dict(
        group=label,
        n=n,
        won=wins,
        lost=losses,
        tied=n - wins - losses,
        delta_pp=round(100 * (wins - losses) / n, 2),
        low_pp=round(100 * (win_ci[0] - loss_ci[1]), 2),
        high_pp=round(100 * (win_ci[1] - loss_ci[0]), 2),
    )


def summarize(base, root, development, pair, archive):
    summary = []
    paired = {}
    details = []
    for batch in [*development, "validation"]:
        for name in json.loads((base / (batch + "-lock.json")).read_text())["policies"]:
            trials = load(base, root, batch, name, archive)
            labels = list(dict.fromkeys(t["group_id"] for t in trials))
            if batch == "validation":
                paired[name] = trials
                labels.append("main")
            summary.extend(
                stats(batch, name, label, group(trials, label)) for label in labels
            )
            for r in trials:
                scene = sample(r["seed"], r["group"], r["start"])
                row = dict(
                    batch=batch,
                    policy=name,
                    case_id=r["case_id"],
                    seed=r["seed"],
                    contrast=round(scene.contrast, 6),
                    start=r["start"],
                    ok=int(r["ok"]),
                )
                for i, key in enumerate(["first", "second"]):
                    t = r["legs"][i] if len(r["legs"]) > i else {}
                    for field in [
                        "direction",
                        "status",
                        "reason",
                        "final_mm",
                        "duration_s",
                        "collision",
                        "dropped",
                        "wrong",
                    ]:
                        row[f"{key}_{field}"] = t.get(field, "")
                details.append(row)
    table(base / "summary.csv", summary)
    table(base / "cases.csv", details)
    table(
        base / "paired.csv",
        [compare(label, paired[pair[0]], paired[pair[1]]) for label in labels],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive",
        action="store_true",
        help="first capture only, requires local audited raw reports",
    )
    args = parser.parse_args()
    summarize(
        D,
        Path("results"),
        ["first", "controls", "h1"],
        ("h1", "fixed_np"),
        args.archive,
    )
    summarize(
        D / "vision",
        Path("results/dh1-vision"),
        ["reference", "candidate"],
        ("h2", "h1"),
        args.archive,
    )
