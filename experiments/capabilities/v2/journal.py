"""Local idempotent simulation orders. An interrupted order can only be inspected."""

from contextlib import closing
import json
import sqlite3
from .jobs import execute
from .station import channel, fingerprint, wire


class Conflict(ValueError):
    pass


def persist(path, key, version, request):
    if not key or not key.strip():
        raise ValueError("blank order identifier")
    identity = fingerprint([version, sorted(request.items())])
    with closing(sqlite3.connect(path, timeout=15)) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS orders(
          id TEXT PRIMARY KEY, identity TEXT NOT NULL,
          output BLOB, checksum TEXT
        );
        CREATE TABLE IF NOT EXISTS events(
          id TEXT NOT NULL, seq INTEGER NOT NULL, data BLOB NOT NULL,
          checksum TEXT NOT NULL, PRIMARY KEY (id,seq)
        );
        """)
        with db:
            db.execute("BEGIN IMMEDIATE")
            item = db.execute(
                "SELECT identity,output,checksum FROM orders WHERE id=?", (key,)
            ).fetchone()
            if item:
                if item[0] != identity:
                    raise Conflict("same key, different request or policy")
                events = []
                chain = identity
                for i, payload, stamp in db.execute(
                    "SELECT seq,data,checksum FROM events WHERE id=? ORDER BY seq",
                    (key,),
                ):
                    event = json.loads(payload)
                    chain = fingerprint([chain, event])
                    if i != len(events) or chain != stamp:
                        raise Conflict("damaged event log")
                    events.append(event)
                if item[1] is None:
                    return {
                        "outcome": "held",
                        "reason": "interrupted",
                        "stop": "journal",
                        "trace": events,
                        "state": dict(held=True, inhibited=True),
                        "cached": True,
                    }
                output = json.loads(item[1])
                if fingerprint([chain, output]) != item[2]:
                    raise Conflict("damaged order")
                return {**output, "trace": events, "cached": True}
            db.execute("INSERT INTO orders(id,identity) VALUES(?,?)", (key, identity))
        chain = identity

        def sink(event):
            nonlocal chain
            chain = fingerprint([chain, event])
            with db:
                db.execute(
                    "INSERT INTO events VALUES(?,?,?,?)",
                    (key, event["index"], wire(event), chain),
                )

        with channel(version) as step:
            output = execute(step, **request, sink=sink)
        events = output.pop("trace")
        with db:
            db.execute(
                "UPDATE orders SET output=?,checksum=? WHERE id=?",
                (wire(output), fingerprint([chain, output]), key),
            )
        return {**output, "trace": events, "cached": False}
