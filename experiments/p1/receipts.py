"""Offline work-order archive. Import only a verified run, never dispatch actions."""

import argparse
import csv
from contextlib import closing
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sqlite3

from .v1 import run, score
from .v1.policies import adaptive


def receipt(row):
    outcome, bad = score.inspect(row)
    run.verify(row["task"] == "F" and outcome and not bad)
    mass = row.get("mass")
    scan = row.get("scan")
    if mass:
        net = adaptive.weigh(mass["packets"], mass["item"], mass["target_mg"])
        run.verify(net == mass["net_mg"])
    if scan:
        run.verify(
            adaptive.register(
                scan["before"],
                scan["frames"],
                row["start"],
                row["issue"]["direction"][1],
            )
            == scan["ok"]
        )
    if row["closed"]:
        run.verify(
            row["mode"] == "normal"
            and row["pin"]["success"]
            and row["device"]["locked"]
        )
    stage = row["events"][-1]
    end = row[stage]
    digest = sha256(
        json.dumps(row, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    net = mass["net_mg"] if mass and mass["ok"] else ("", "")
    return dict(
        order_id=f"P1-{row['seed']}",
        item=mass["item"] if mass else "",
        scenario=row["mode"],
        start=row["start"],
        layout=row["layout"],
        net_a_mg=net[0],
        net_b_mg=net[1],
        state="closed" if row["closed"] else "hold",
        owner=row["owner"],
        stage=stage,
        reason=end.get("status") if stage == "issue" else end.get("reason", "rejected"),
        sha256=digest,
    )


def receipts():
    score.audit(run.VAL)
    return [
        receipt(r) for r in run.b.read(run.VAL / "rows.jsonl.gz") if r["task"] == "F"
    ]


def table(records):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return out.getvalue()


def persist(path, records):
    """All or nothing. The same order with different evidence needs review."""
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, receipt TEXT NOT NULL)"
        )
        for rec in records:
            key = rec["order_id"]
            data = json.dumps(rec, allow_nan=False, sort_keys=True)
            db.execute(
                "INSERT INTO orders VALUES (?,?) ON CONFLICT(id) DO NOTHING",
                (key, data),
            )
            stored = db.execute(
                "SELECT receipt FROM orders WHERE id=?", (key,)
            ).fetchone()
            if stored != (data,):
                raise ValueError(f"Conflicting receipt for {key}")
        return db.total_changes


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--db", type=Path)
    args = cli.parse_args()
    records = receipts()
    if args.db:
        print(persist(args.db, records), "new orders")
    else:
        print(table(records), end="")
