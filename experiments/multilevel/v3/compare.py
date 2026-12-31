"""Pair archived runs by the full v2 condition tuple, without pooling diagnostics."""

import csv
import json
from rig import HERE

FIELDS = ("id", "f", "drop", "restart", "block", "gust", "dt")


def pairs():
    base, current = [
        json.loads((folder / "checks.json").read_text())["runs"]
        for folder in [HERE.parent / "v2", HERE]
    ]
    seen = set()
    for i, (a, b) in enumerate(zip(base, current, strict=True)):
        condition = tuple(a[k] for k in FIELDS)
        if condition in seen or condition != tuple(b[k] for k in FIELDS):
            raise ValueError(f"Unmatched or duplicate condition {i}")
        seen.add(condition)
        yield i, a, b


def summary(r):
    return [
        r["stop"],
        int(r["passed"]),
        *r["peak"],
        len(r["checks"]),
        sum(int(c[3]) for c in r["checks"]),
        sum(e["kind"] == "collision" for e in r["events"]),
        r["duration"],
    ]


def write(file):
    metrics = [
        "stop",
        "passed",
        "tilt_deg",
        "bottle_offset_mm",
        "tray_error_mm",
        "fork_error_mm",
        "checks",
        "seated",
        "collision_pairs",
        "duration_s",
    ]
    writer = csv.writer(file, lineterminator="\n")
    writer.writerow(
        ["index", *FIELDS, *[v + "_" + m for v in ("v2", "v3") for m in metrics]]
    )
    for i, a, b in pairs():
        writer.writerow([i, *[b[k] for k in FIELDS], *summary(a), *summary(b)])


if __name__ == "__main__":
    with (HERE / "comparison.csv").open("w", newline="") as out:
        write(out)
