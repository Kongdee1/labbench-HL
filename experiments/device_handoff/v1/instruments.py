"""Standalone, local JSON-lines twins. No policy imports, network or device drivers."""

import json
import random
import sqlite3
import sys
from contextlib import closing
from hashlib import sha256


def encode(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":"), sort_keys=True)


def observe(request, fixture):
    """The physical model exists only in this process. Both heads share electronics."""
    rng = random.Random(fixture["noise"])
    gain = rng.uniform(0.94, 1.06)
    offset = rng.uniform(0.015, 0.04)

    def sense(grey):
        return round(gain * grey + offset + rng.uniform(-0.002, 0.002), 8)

    fault = fixture["fault"]
    black, white = sense(0), sense(1)
    ref = dict(
        device="R01", black=black, white=black if fault == "reference" else white
    )
    values = {}
    for index, tile in enumerate(fixture["field"]):
        grey = fixture["volume"] / 500 * (1 + fixture["mass"] / 50 * (tile - 1))
        values[f'{request["item"]}-{index}'] = sense(grey)
    if fault == "missing_zone":
        values.popitem()
    run = "R-" + sha256(encode(request).encode()).hexdigest()[:20]
    raw = encode(
        dict(**request, run=run, reference=ref, readings=values, unit="a.u.", version=1)
    )
    locked = [1, 1, 0]
    stopped = [1, 0, int(fault != "spinning")]
    access = [int(not lock and stop) for lock, stop in zip(locked, stopped)]
    temperatures = [
        [i, 20 + rng.uniform(-0.2, 0.2)]
        for i in range(10)
        if not (i == 4 and fault == "gap")
    ]
    return dict(
        run=run,
        raw=raw,
        temperatures=temperatures,
        locked=locked,
        stopped=stopped,
        access=access,
        release={"timeout": 7, "late": 6}.get(fault, 3),
        fault=fault,
    )


class Rack:
    """One paired acquisition per action. Querying never changes the acquisition."""

    def __init__(self, db):
        self.db = db
        self.fixtures = {}
        db.execute(
            "CREATE TABLE IF NOT EXISTS runs(action TEXT PRIMARY KEY, request TEXT NOT NULL, capture TEXT NOT NULL)"
        )

    def call(self, op, action, **args):
        if op == "ready":
            return ["D01", "R01"]
        if op == "fixture":
            self.fixtures[action] = args
            return True
        row = self.db.execute(
            "SELECT request, capture FROM runs WHERE action=?", (action,)
        ).fetchone()
        if op == "start":
            request = args["request"]
            if request["action"] != action or request["device"] != "D01":
                return {"error": "identity"}
            if row and row[0] != encode(request):
                return {"error": "conflict"}
            if not row:
                capture = observe(request, self.fixtures.pop(action))
                row = (encode(request), encode(capture))
                with self.db:
                    self.db.execute("INSERT INTO runs VALUES (?,?,?)", (action, *row))
                if capture["fault"] == "start_lost":
                    return None
        if not row:
            return None
        req, record = map(json.loads, row)
        run = record["run"]
        if op in ("lookup", "start"):
            return dict(request=req, run=run)
        if args["run"] != run:
            return {"error": "run"}
        if op == "complete":
            return dict(
                run="unrelated" if record["fault"] == "wrong_run" else run,
                action=action,
                item=req["item"],
                version=1,
                state="done",
                elapsed=10,
                **{
                    k: record[k]
                    for k in ("temperatures", "locked", "stopped", "access", "raw")
                },
            )
        if op == "permit":
            return dict(
                run=run,
                item=req["item"],
                clock=args["clock"],
                granted=args["clock"] >= record["release"],
                clear=bool(record["access"][-1]),
            )
        return {"error": "unknown"}


if __name__ == "__main__":
    with closing(sqlite3.connect(sys.argv[1])) as database:
        rack = Rack(database)
        for line in sys.stdin:
            print(encode(rack.call(**json.loads(line))), flush=True)
