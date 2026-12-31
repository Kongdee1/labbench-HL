"""Generate reviewable time and station records from both sealed batches."""

import csv
import json
from io import StringIO
from statistics import mean
import sys
from . import run


def motion(row):
    durations = {}
    for e in row["result"]["log"]:
        if "outcome" not in e:
            continue
        m = e["outcome"]
        durations[e["event"]] = m.get(
            "duration_s",
            m.get("seconds", sum(t.get("seconds", 0) for t in m.get("legs", []))),
        )
    return [durations.get(k) for k in ("issue", "dock", "handle", "return")]


def table():
    out = StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        [
            "batch",
            "seed",
            "order",
            "model",
            "condition",
            "issue_s",
            "dock_s",
            "load_unload_s",
            "return_s",
            "motion_s",
            "stopped_at",
            "box_at",
            "owner",
            "closed",
            "check_ok",
        ]
    )
    for phase, path in [
        ("old", run.b.HERE / "integration"),
        ("diy", run.HERE / "development"),
        ("validation", run.HERE / "validation"),
    ]:
        totals = []
        for row in run.b.read(path / "rows.jsonl.gz"):
            if row["kind"] not in ("chain", "blocked"):
                continue
            r = row["result"]
            last = run.review.check_order(row)
            times = motion(row)
            total = round(sum(t or 0 for t in times), 4)
            if last["closed"]:
                totals.append(total)
            w.writerow(
                [
                    phase,
                    row["seed"],
                    r["ids"]["order"],
                    row["name"],
                    row["group"],
                    *times,
                    total,
                    r["stop"],
                    last["box_at"],
                    last["owner"],
                    int(last["closed"]),
                    int(r["ok"]),
                ]
            )
        print(phase, len(totals), round(mean(totals), 3))
    return out.getvalue()


if __name__ == "__main__":
    run.main("audit")
    folder = run.HERE / "development"
    run.validate.check(
        json.loads((folder / "freeze.json").read_text())["signature"] == run.signature()
    )
    path = run.HERE / "orders.csv"
    s = table()
    if sys.argv[1:] == ["--write"]:
        with path.open("x") as f:
            f.write(s)
    else:
        run.validate.check(path.read_text() == s)
