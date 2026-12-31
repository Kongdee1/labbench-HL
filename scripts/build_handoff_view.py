"""Build a file:// friendly H1 replay solely from frozen validation records."""

import argparse
import csv
import gzip
import json

from experiments.capabilities.v2.jobs import TABLE
from experiments.capabilities.v2.station import wire
from experiments.device_handoff.v1.study import HERE, main as verify


def build():
    verify("verify")
    folder = HERE / "validation"
    with TABLE.open(encoding="utf-8-sig") as f:
        actions = {r["id"]: [r["action"], r["success"]] for r in csv.DictReader(f)}
    templates = {}
    rows = []
    with gzip.open(folder / "records.jsonl.gz") as f:
        for line in f:
            record = json.loads(line)
            row = record["row"]
            events = record["timeline"]
            pattern = [
                (
                    e["phase"],
                    e.get("code", e["event"]),
                    e.get("ok", True),
                    e.get("clock"),
                    e.get("granted"),
                    e.get("clear"),
                )
                for e in events
            ]
            index = templates.setdefault(tuple(pattern), len(templates))
            rows.append(
                dict(
                    **row,
                    sequence=index,
                    raw=record["captured"],
                    ticks=[e.get("tick") for e in events],
                    receipt=record["local"]["receipt"],
                    conflict=record["received"] if row["fault"] == "conflict" else None,
                    zones=[
                        [z["truth"], z["raw"], z["corrected"]] for z in record["zones"]
                    ],
                )
            )
    with (folder / "profiles.csv").open() as f:
        profiles = list(csv.DictReader(f))
    with (folder / "challenges.csv").open() as f:
        challenges = list(csv.DictReader(f))
    assert len(rows) == 576 and len({r["order"] for r in rows}) == len(rows)
    data = dict(
        actions=actions,
        rows=rows,
        sequences=list(templates),
        profiles=profiles,
        challenges=challenges,
    )
    return b"const H1 = " + wire(data) + b";\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    out = HERE / "replay-data.js"
    blob = build()
    if parser.parse_args().check:
        if out.read_bytes() != blob:
            raise SystemExit("replay data differ")
    else:
        out.write_bytes(blob)
