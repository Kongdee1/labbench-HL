"""Local instrument transport and two independent durable stores for SIM results."""

from contextlib import contextmanager, closing
from hashlib import sha256
import json
from pathlib import Path
import selectors
import sqlite3
import subprocess
import sys
from typing import Protocol

from ...capabilities.v2.station import wire


class InstrumentPort(Protocol):
    def call(self, op, action, **args): ...


class Pipe:
    def __init__(self, proc):
        self.proc = proc

    def call(self, op, action, **args):
        self.proc.stdin.write(wire(dict(op=op, action=action, **args)) + b"\n")
        self.proc.stdin.flush()
        with selectors.DefaultSelector() as sel:
            sel.register(self.proc.stdout, selectors.EVENT_READ)
            if not sel.select(5):
                raise TimeoutError("instrument did not answer")
        reply = self.proc.stdout.readline()
        if not reply:
            raise ConnectionError("instrument disconnected")
        return json.loads(reply)


@contextmanager
def connected(directory):
    path = Path(directory)
    path.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen(
        [
            sys.executable,
            "-I",
            "-B",
            "-u",
            str(Path(__file__).with_name("instruments.py")),
            str(path / "rack.sqlite"),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as proc:
        try:
            port = Pipe(proc)
            if port.call("ready", "") != ["D01", "R01"]:
                raise ConnectionError("instrument rack not ready")
            yield port
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()


def digest(raw):
    return sha256(raw.encode()).hexdigest()


def result_key(raw):
    data = json.loads(raw)
    return "/".join(
        [
            "SIM",
            data["order"],
            data["action"],
            data["device"],
            data["run"],
            data["item"],
            str(data["version"]),
        ]
    )


class Store:
    """Each operation reopens SQLite. Restart needs the spool path and order only."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=True)
        with self.local() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS spool(
                job TEXT PRIMARY KEY, item TEXT NOT NULL, token TEXT UNIQUE, raw TEXT, sha TEXT,
                returned TEXT, receipt TEXT, closed INTEGER NOT NULL DEFAULT 0)""")
        with self.receiver() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS records(token TEXT PRIMARY KEY, raw TEXT NOT NULL)"
            )

    @contextmanager
    def connect(self, name):
        with closing(sqlite3.connect(self.path / name)) as db, db:
            db.row_factory = sqlite3.Row
            yield db

    def local(self):
        return self.connect("spool.sqlite")

    def receiver(self):
        return self.connect("receiver.sqlite")

    def begin(self, order, item):
        with self.local() as db:
            inserted = db.execute(
                "INSERT OR IGNORE INTO spool(job,item) VALUES (?,?)", (order, item)
            )
            if not inserted.rowcount:
                raise ValueError("existing order: never repeat motion")

    def get(self, order):
        with self.local() as db:
            return dict(
                db.execute("SELECT * FROM spool WHERE job=?", (order,)).fetchone()
            )

    def queue(self, outbox):
        order, item, device = outbox["binding"]
        raw = outbox["raw"]
        data = json.loads(raw)
        if (
            (
                data["order"],
                data["item"],
                device,
                data["device"],
                data["action"],
                data["version"],
            )
            != (order, item, "reader", "D01", order + "-read", 1)
            or digest(raw) != outbox["sha"]
            or outbox["version"] != "v1"
        ):
            raise ValueError("unbound file")
        with self.local() as db:
            saved = db.execute(
                "UPDATE spool SET token=?,raw=?,sha=? WHERE job=? AND item=? AND raw IS NULL",
                (result_key(raw), raw, digest(raw), order, item),
            )
            if not saved.rowcount:
                raise ValueError("unknown or already queued")

    def returned(self, order, item):
        with self.local() as db:
            saved = db.execute(
                "UPDATE spool SET returned=? WHERE job=? AND item=? AND raw IS NOT NULL AND returned IS NULL",
                (item, order, item),
            )
            if not saved.rowcount:
                raise ValueError("unconfirmed return")

    def lookup(self, token):
        with self.receiver() as db:
            row = db.execute(
                "SELECT raw FROM records WHERE token=?", (token,)
            ).fetchone()
            if row:
                return [token, digest(row["raw"]), "receipt-" + digest(token)]

    def put(self, token, raw):
        if result_key(raw) != token:
            raise ValueError("wrong result key")
        with self.receiver() as db:
            db.execute("INSERT OR IGNORE INTO records VALUES (?,?)", (token, raw))
        return self.lookup(token)

    def deliver(self, order, *, offline=False, lose_ack=False):
        row = self.get(order)
        token, raw = row["token"], row["raw"]
        if not token or result_key(raw) != token or digest(raw) != row["sha"]:
            raise ValueError("spool damaged")
        if offline:
            return "offline", None
        known = self.lookup(token)
        if known:
            return "lookup", known
        ack = self.put(token, raw)
        return ("lost", None) if lose_ack else ("posted", ack)

    def confirm(self, order, ack):
        row = self.get(order)
        if (
            not ack
            or not row["raw"]
            or digest(row["raw"]) != row["sha"]
            or result_key(row["raw"]) != row["token"]
            or ack[:2] != [row["token"], row["sha"]]
            or self.lookup(row["token"]) != ack
        ):
            raise ValueError("unconfirmed result")
        with self.local() as db:
            db.execute("UPDATE spool SET receipt=? WHERE job=?", (ack[-1], order))

    def close(self, order):
        with self.local() as db:
            changed = db.execute(
                """UPDATE spool SET closed=1 WHERE job=? AND returned=item
                AND receipt IS NOT NULL AND closed=0""",
                (order,),
            )
            if not changed.rowcount:
                raise ValueError("missing receipt or duplicate close")
