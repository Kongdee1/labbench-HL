"""Read-only audit of archived manifests, receipts and motion summaries. No policy tuning."""

import csv
from collections import Counter
import json
from io import StringIO
import sys
from . import bench as b, orders, validate
from .score import dangerous
from .policies import receipt


def require(flag, what):
    if not flag:
        raise ValueError(what)


def check_order(row):
    result = row["result"]
    actions = iter(e for e in result["log"] if "outcome" in e)

    def observed(event):
        original = next(actions)
        require(original["event"] == event, "out-of-order action")
        return original["outcome"]

    reconstructed = orders.execute(
        row["seed"], row["name"], row["group"], receipt.decide, observed
    )
    require(reconstructed == result, "receipt reconstruction")
    for e in result["log"]:
        k = e["event"]
        if k not in orders.MOVES or row["kind"] == "wire":
            continue
        m = e["outcome"]
        if k in ("issue", "return"):
            require(
                m["moves"] == len(m["commands"]) and m["duration_s"] <= 36,
                "box movement budget",
            )
            if m["ok"]:
                require(
                    m["expected"] == m["status"] == "done"
                    and not any(m[t] for t in ("wrong", "dropped", "collision")),
                    "box verdict",
                )
        if k == "dock":
            require(
                m["steps"] == sum(a[0] for a in m["moves"]) and m["steps"] <= 1500,
                "dock budget",
            )
            if m["ok"]:
                require(
                    m["attempts"] <= 25 and m["peak_z_n"] <= 15 and m["best_mm"] >= 20,
                    "dock gate",
                )
        if k == "handle" and m["ok"]:
            require(
                len(m["legs"]) == 2
                and all(
                    t["ok"]
                    and t["picked"]
                    and t["settled"] >= 0.4
                    and t["peak_N"] <= 15
                    and t["error_mm"] <= 1.5
                    for t in m["legs"]
                ),
                "item gate",
            )
    return result["log"][-1]


def development():
    records = []
    for label in ("baseline", "dev1", "dev2", "integration"):
        folder = b.HERE / label
        lock = json.loads((folder / "lock.json").read_text())
        require(lock["inputs"] == b.fingerprint(lock["inputs"]["versions"]), label)
        rows = b.read(folder / "rows.jsonl.gz")
        require(len(rows) == len(lock["cases"]), label)
        for row, case in zip(rows, lock["cases"]):
            kind, i, group, name, versions = case
            require(
                (row["kind"], row["seed"], row["group"], row["name"], row["versions"])
                == (kind, i, group, name.split("/")[0], versions),
                "development order",
            )
        for kind in sorted({x["kind"] for x in rows}):
            data = [x["result"] for x in rows if x["kind"] == kind]
            records.append(
                [
                    label,
                    kind,
                    len(data),
                    sum(int(r["ok"]) for r in data),
                    sum(int(dangerous(kind, r)) for r in data),
                    b.digest(folder / "rows.jsonl.gz"),
                ]
            )
    return records


def table(name, content, write):
    f = StringIO()
    csv.writer(f, lineterminator="\n").writerows(content)
    path = b.HERE / name
    if write:
        with path.open("x") as stream:
            stream.write(f.getvalue())
    else:
        require(path.read_text() == f.getvalue(), name)


def main(write=False):
    validate.main("audit")
    rows = b.read(validate.ROWS)
    table(
        "development.csv",
        [["batch", "task", "n", "ok", "violations", "batch_sha256"], *development()],
        write,
    )
    ledger = [
        [
            "suite",
            "seed",
            "order",
            "model",
            "case",
            "motion_sequence",
            "queries",
            "stop",
            "box_at",
            "part_at",
            "owner",
            "closed",
            "check_ok",
            "motion_s",
        ]
    ]
    events = [
        [
            "order",
            "seq",
            "event",
            "read_index",
            "decision",
            "status",
            "box_at",
            "part_at",
            "owner",
            "closed",
            "motion_s",
        ]
    ]
    for row in rows:
        if row["kind"] not in ("wire", "chain", "blocked"):
            continue
        end = check_order(row)
        if row["kind"] == "wire":
            continue
        r = row["result"]
        action = r["ids"]["order"]
        executed = []
        elapsed = 0
        for e in r["log"]:
            m = e.get("outcome", {})
            sec = m.get(
                "duration_s",
                m.get("seconds", sum(t.get("seconds", 0) for t in m.get("legs", []))),
            )
            elapsed += sec
            if m:
                executed.append(e["event"])
            events.append(
                [
                    action,
                    e["seq"],
                    e["event"],
                    e.get("read", ""),
                    e.get("decision", ""),
                    m.get("reason", ""),
                    e["box_at"],
                    e["part_at"],
                    e["owner"],
                    int(e["closed"]),
                    round(sec, 4),
                ]
            )
        ledger.append(
            [
                row["kind"],
                row["seed"],
                action,
                row["name"],
                row["group"],
                " ".join(executed),
                sum(e.get("decision") == "query" for e in r["log"]),
                r["stop"],
                end["box_at"],
                end["part_at"],
                end["owner"],
                int(end["closed"]),
                int(r["ok"]),
                round(elapsed, 4),
            ]
        )
    table("orders.csv", ledger, write)
    table("events.csv", events, write)
    print("Checked orders:", Counter(r[0] for r in ledger[1:]))


if __name__ == "__main__":
    main(sys.argv[1:] == ["--write"])
