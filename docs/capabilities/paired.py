"""Reconstruct first-start examples and export pointwise changes, including losses."""

import csv
import gzip
import json
from pathlib import Path
import sys
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.capabilities.v3.run import verified_report, HERE, csv_bytes
from experiments.capabilities.v3.trials import anchors, subset
from experiments.capabilities.v3.challenges import alter
from experiments.capabilities.v3.channel import channel
from experiments.capabilities.v2.jobs import execute
from experiments.capabilities.v2.station import fingerprint

DIR = HERE / "validation"


def log(name):
    raw = gzip.decompress((DIR / (name + ".jsonl.gz")).read_bytes())
    return [json.loads(line) for line in raw.splitlines()]


def points():
    def row(key, seed, index, unit, a, b, mode="normal", target="", drift=0):
        return dict(
            id=key,
            seed=seed,
            index=index,
            mode=mode,
            target_ul=target,
            drift=drift,
            metric=unit,
            C2=a,
            C3=b,
            change=b - a,
            outcome="better" if b < a else "same" if b == a else "worse",
        )

    for group in ("plans", "orders", "drift"):
        records = log(group)
        for a, b in zip(subset(records, "C2"), subset(records, "C3"), strict=True):
            seed = a["seed"]
            assert all(
                a.get(k) == b.get(k)
                for k in (
                    "index",
                    "seed",
                    "mode",
                    "settings",
                    "drift",
                    "job",
                    "expected",
                )
            )
            if group == "plans":
                for code, k in [("PLAN04", "switches"), ("PLAN05", "seconds")]:
                    yield row(code, seed, a["index"], k, a[k], b[k])
            elif "motion" in a:
                for i, (left, right) in enumerate(
                    zip(a["motion"], b["motion"], strict=True)
                ):
                    assert left["steps"] == right["steps"]
                    for code, k in [("NAV01", "max_delta_mm"), ("NAV02", "dock_mm")]:
                        yield row(code, seed, i, k, left[k], right[k])
            elif a["job"] == "volume" and a["mode"] in ("normal", "double"):
                yield row(
                    "VOL07",
                    seed,
                    0,
                    "abs_error_ul",
                    abs(a["error_ul"]),
                    abs(b["error_ul"]),
                    a["mode"],
                    a["settings"]["target"],
                    a.get("drift", 0),
                )


def examples(report):
    seed = report["start"]
    archive = log("checks")
    sample = [r for r in archive if r["seed"] == seed]
    unique = len({(r["id"], r["altered"]) for r in archive})
    actual = []
    byid = defaultdict(list)
    with channel(None) as old, channel(report["tuning"]) as new:
        for job in dict.fromkeys(r["job"] for r in sample):
            kwargs = (
                {"release": 3}
                if job == "room"
                else {"target": 200, "multiplier": 1}
                if job == "volume"
                else {}
            )
            first = execute(old, job, seed, **kwargs)
            for event, record in zip(
                first["trace"], anchors(first, old, new), strict=True
            ):
                actual.append(record)
                raw = event["inputs"]
                k = event["id"]
                altered = alter(k, raw)
                changed = [
                    name
                    for name in raw
                    if fingerprint(raw[name]) != fingerprint(altered[name])
                ]
                if not changed:
                    raise ValueError(k)
                byid[k].append(
                    dict(
                        index=event["index"],
                        fields=changed,
                        before={f: raw[f] for f in changed},
                        after={f: altered[f] for f in changed},
                        C2=record["C2"],
                        C3=record["C3"],
                    )
                )
    if actual != sample:
        raise ValueError("C3 sample mismatch")
    return byid, unique


def bundle(ids):
    report = verified_report()
    byid, unique = examples(report)
    with (DIR / "actions.csv").open() as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    assert set(byid) == set(rows) == ids
    if csv_bytes(points()) != (HERE / "paired.csv").read_bytes():
        raise ValueError("paired export differs")
    return dict(
        seed=report["start"],
        scores=report["scores"],
        rows=rows,
        examples=byid,
        unique=unique,
    )


if __name__ == "__main__":
    verified_report()
    target = HERE / "paired.csv"
    content = csv_bytes(points())
    if target.exists():
        if content != target.read_bytes():
            raise ValueError("paired records changed")
    else:
        target.write_bytes(content)
