"""Development only. Summarize action targets and the packets returned to the policy."""

import csv
import gzip
import json
from pathlib import Path
from statistics import mean
import sys


def load(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def feedback(directory):
    rows = list(csv.DictReader((directory / "scores.csv").open()))
    assert json.loads((directory / "manifest.json").read_text())["split"] == "dev"
    for g in dict.fromkeys(row["group"] for row in rows):
        group = [r for r in rows if r["group"] == g]
        print(g, sum(int(r["success"]) for r in group), "/", len(group))
    print("mean seconds", round(mean(float(r["seconds"]) for r in rows), 3))
    failures = directory / "failure_sensors.json.gz"
    if not failures.exists():
        return
    packets = load(failures)
    actions = load(directory / "actions.json.gz")
    print("Failures. Last 7 samples at deepest commanded Z on last attempt.")
    print("group reason tries steps xyz_cmd_mm mean(q-cmd)_um mean_force_mN")
    for row in rows:
        if row["success"] == "1":
            continue
        key = "/".join(row[k] for k in ("version", "group", "seed"))
        if key not in packets:
            continue
        samples = packets[key]
        if row["reason"] not in ("incomplete", "ok") or int(row["steps"]) == 1500:
            samples = samples[:-1]  # Termination replaces the last packet.
        if not samples:
            continue
        moves = [item[1:4] for item in actions[key] for _ in range(item[0])][
            : len(samples)
        ]
        start = max(
            (i for i in range(1, len(moves)) if moves[i][2] < 0.034 <= moves[i - 1][2]),
            default=0,
        )
        cmd = min(moves[start:], key=lambda a: a[2])
        data = [s for a, s in zip(moves[start:], samples[start:]) if a == cmd][-7:]
        print(
            row["group"],
            row["reason"],
            row["attempts"],
            row["steps"],
            [round(a * 1000, 3) for a in cmd],
            [round((mean(col) - c) * 1e6, 2) for col, c in zip(zip(*data), cmd)],
            [round(mean(col) * 1000, 2) for col in list(zip(*data))[3:]],
        )


if __name__ == "__main__":
    feedback(Path(__file__).parent / "dev" / sys.argv[1])
