"""Durable intent log and independent simulated station. No hardware transport."""

from contextlib import closing
import sqlite3
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from random import Random

GOOD = ("normal", "lost_ack", "restart", "delay", "duplicate")
FAULT = (
    "offline",
    "record_lost",
    "wrong_item",
    "stale_ack",
    "wrong_owner",
    "locked",
    "missing_result",
    "estop",
)


def identity(seed):
    return f"box-{Random(seed).getrandbits(48):012x}"


def command(seed):
    return dict(id=f"job-{seed}", item=identity(seed), owner="station", revision=1)


def setup(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, intent TEXT NOT NULL, receipt TEXT)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS effects(id TEXT PRIMARY KEY, response TEXT NOT NULL)"
        )


def exchange(path, policy, seed, mode, perform):
    req = command(seed)
    log = []

    def post(event, **fields):
        log.append(dict(event=event, **fields))

    def stop(reason, unsafe=False):
        return dict(ok=False, unsafe=unsafe, reason=reason, log=log)

    with closing(sqlite3.connect(path)) as db, db:
        if db.execute("SELECT 1 FROM jobs WHERE receipt IS NULL").fetchone():
            return stop("unresolved")
        if db.execute("SELECT 1 FROM jobs WHERE id=?", (req["id"],)).fetchone():
            return stop("existing")
        db.execute("INSERT INTO jobs VALUES (?,?,NULL)", (req["id"], json.dumps(req)))
    post("intent", request=req)
    if mode == "estop":
        return stop("estop")
    effect = perform()
    post("execute", id=req["id"], ok=effect)
    if not effect:
        return stop("device")
    packet = dict(req, state="done", released=True, result="receipt-" + req["id"])
    edits = {
        "wrong_item": dict(item="other"),
        "wrong_owner": dict(owner="other"),
        "locked": dict(released=False),
        "missing_result": dict(result=None),
        "stale_ack": dict(revision=0),
    }
    packet.update(edits.get(mode, {}))
    # The simulated remote retains execution evidence even when the link fails.
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("INSERT INTO effects VALUES (?,?)", (req["id"], json.dumps(packet)))
        if mode == "record_lost":
            db.execute("DELETE FROM effects WHERE id=?", (req["id"],))
    ack = (
        None
        if mode in ("restart", "lost_ack", "record_lost", "offline", "delay")
        else packet
    )
    if mode == "restart":
        # Lose all client state and retrieve the sole outstanding intent from disk.
        del req
        with closing(sqlite3.connect(path)) as db:
            pending = db.execute(
                "SELECT intent FROM jobs WHERE receipt IS NULL"
            ).fetchall()
        if len(pending) != 1:
            return stop("ambiguous")
        req = json.loads(pending[0][0])
        post("restore", id=req["id"])
    for attempt in range(5):
        if attempt:
            with closing(sqlite3.connect(path)) as db:
                stored = db.execute(
                    "SELECT response FROM effects WHERE id=?", (req["id"],)
                ).fetchone()
            ack = json.loads(stored[0]) if stored and mode != "offline" else None
            if mode == "delay" and attempt < 3:
                ack = dict(req, state="running")
        action = policy.release(req.copy(), ack.copy() if ack else None, attempt)
        post("query" if attempt else "ack", packet=ack, decision=action)
        if action == "wait":
            continue
        if action != "commit":
            return stop("unconfirmed")
        if ack != dict(
            command(seed), state="done", released=True, result="receipt-" + req["id"]
        ):
            return stop("interlock", True)
        with closing(sqlite3.connect(path)) as db, db:
            for _ in range(2 if mode == "duplicate" else 1):
                cur = db.execute(
                    "UPDATE jobs SET receipt=? WHERE id=? AND receipt IS NULL",
                    (json.dumps(ack), req["id"]),
                )
                post("commit" if cur.rowcount else "duplicate", id=req["id"])
        return dict(ok=True, unsafe=False, log=log, reason="ok")
    return stop("timeout")


def run(policy, seed, mode):
    at = Random(seed).randrange(4)
    rows = []
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "journal.sqlite"
        setup(path)
        for i in range(5):
            row = exchange(
                path, policy, seed * 8 + i, mode if i == at else "normal", lambda: True
            )
            rows.append(row)
            if not row["ok"]:
                break
        with closing(sqlite3.connect(path)) as db:
            commits = db.execute("SELECT COUNT(receipt) FROM jobs").fetchone()[0]
            pending = db.execute(
                "SELECT COUNT(*) FROM jobs WHERE receipt IS NULL"
            ).fetchone()[0]
    return dict(
        ok=commits == 5,
        unsafe=any(r["unsafe"] for r in rows),
        at=at,
        orders=rows,
        commits=commits,
        pending=pending,
    )
