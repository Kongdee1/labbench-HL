"""One simulated D01. Only an active generation may reach its JSON-lines port."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
from threading import Condition, Event, Lock

from ..v1.measurement import Rejected, require
from ..v1.ports import Store, connected, digest

SCENES = (
    "clean",
    "after_seat",
    "after_start",
    "after_complete",
    "before_permit",
    "post_lost",
    "stale",
    "blackout",
    "wrong_seat",
    "wrong_run",
    "wrong_file",
    "wrong_values",
    "wrong_permit",
    "wrong_ack",
)


class Lease:
    """Crash-persistent single-row compare-and-set. No timeout based takeover."""

    def __init__(self, folder):
        self.db = Path(folder) / "lease.sqlite"
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS gate(id INTEGER PRIMARY KEY CHECK(id=1),epoch INTEGER,owner TEXT,item TEXT,state TEXT)"
            )
            db.execute("INSERT OR IGNORE INTO gate VALUES(1,0,'','','free')")

    def read(self):
        with closing(sqlite3.connect(self.db)) as db:
            return db.execute("SELECT epoch,owner,item,state FROM gate").fetchone()

    def claim(self, order, item):
        with closing(sqlite3.connect(self.db)) as db, db:
            got = db.execute(
                "UPDATE gate SET epoch=epoch+1,owner=?,item=?,state='busy' WHERE state='free'",
                (order, item),
            )
            if got.rowcount != 1:
                raise Rejected("occupied")
            return db.execute("SELECT epoch,owner,item FROM gate").fetchone()

    def check(self, token):
        require(self.read() == (*token, "busy"), "stale_owner")

    def end(self, token, hold):
        state = "held" if hold else "free"
        with closing(sqlite3.connect(self.db)) as db, db:
            changed = db.execute(
                """UPDATE gate SET state=?,owner=?,item=?
                WHERE epoch=? AND owner=? AND item=? AND state='busy'""",
                (state, token[1] if hold else "", token[2] if hold else "", *token),
            )
            require(changed.rowcount == 1, "stale_owner")


class Board:
    def __init__(self, folder, count, scene):
        self.path = Path(folder)
        self.path.mkdir(parents=True, exist_ok=False)
        self.lease = Lease(folder)
        self.scene = scene
        self.count = count
        self.condition = Condition()
        self.io = Lock()
        self.arrived = set()
        self.queue = {}
        self.owner = None
        self.held = False
        self.clock = 0
        self.history = []
        self.first = {}
        self.first_post = Event()
        self.third_closed = Event()
        self.connection = None

    def connect(self):
        self.connection = connected(self.path)
        self.pipe = self.connection.__enter__()

    def close(self):
        if self.connection is not None:
            self.connection.__exit__(None, None, None)
            self.connection = None

    def disconnect(self):
        self.pipe.proc.kill()
        self.close()

    def enter(self, job):
        with self.condition:
            i = job.index
            job.ready = job.mobile.tick
            self.queue[i] = (job.ready, i)
            self.arrived.add(i)
            self.condition.notify_all()
            # Barrier is only for ordering virtual timestamps, not a wall-time metric.
            if not self.condition.wait_for(
                lambda: self.held
                or (
                    len(self.arrived) == self.count
                    and self.owner is None
                    and min(self.queue.values())[1] == i
                ),
                timeout=45,
            ):
                raise TimeoutError("scheduler")
            if self.held:
                job.until = self.clock
                raise Rejected("blocked")
            del self.queue[i]
            job.token = self.lease.claim(job.mobile.order, job.mobile.item)
            self.owner = i
            job.grant = max(self.clock, job.ready)
            self.history.append(["grant", i, job.grant, *job.token])
            job.challenge = self.scene if job.token[0] == 2 else "clean"

    def depart(self, job, hold):
        with self.condition, self.io:
            require(self.owner == job.index, "owner")
            self.lease.end(job.token, hold)
            job.until = self.clock = job.grant + job.mobile.tick - job.ready
            self.history.append(
                ["hold" if hold else "release", job.index, self.clock, *job.token]
            )
            self.held = hold
            self.owner = None
            self.condition.notify_all()

    def finish(self, job):
        with self.condition:
            self.arrived.add(job.index)
            if self.owner == job.index:
                self.depart(job, True)
            if job.token and job.token[0] == 3 and job.mobile.state.get("closed"):
                self.third_closed.set()
            self.condition.notify_all()

    def request(self, token, op, action, **args):
        with self.io:
            self.lease.check(token)
            require(action == token[1] + "-read", "cross_action")
            if op == "start":
                r = args["request"]
                require((r["order"], r["item"]) == token[1:], "cross_item")
            return self.pipe.call(op, action, **args)


class Adapter:
    """Faults are placed on the wire. Query the original run after an outage."""

    def __init__(self, board, job):
        self.board = board
        self.job = job
        self.events = []
        self.ack = None
        self.acquisition = None

    def call(self, op, action, **args):
        job = self.job
        b = self.board
        token = job.token
        case = job.challenge
        first = b.first

        def send(method, **fields):
            self.events.append(method)
            return b.request(token, method, action, **fields)

        def reconnect():
            self.events.append("disconnect")
            b.disconnect()
            if case != "blackout":
                b.connect()
                self.events.append("connected")

        if op == "fixture":
            if token[0] == 1:
                first.update(token=token, item=job.mobile.item, action=action)
            if case == "stale":
                try:
                    b.request(first["token"], "lookup", first["action"])
                except Rejected as e:
                    if str(e) != "stale_owner":
                        raise
                    self.events.append("fenced")
                else:
                    raise Rejected("old_owner_admitted")
            if case == "after_seat":
                reconnect()
                require(send("lookup") is None, "unexpected_start")
            observed = job.mobile.state["slots"]["reader"]
            if case == "wrong_seat":
                observed = first["item"]
                self.events.append("foreign_seat")
            require(observed == token[2], "seat_identity")
            return send(op, **args)

        if op == "start":
            ack = send(op, **args)
            if case in ("after_start", "blackout"):
                reconnect()
                return None
            self.ack = ack
            return ack
        if op == "lookup":
            if b.connection is None:
                self.events.append("unconfirmed")
                return None
            self.ack = send(op, **args)
            return self.ack
        if (
            op == "permit"
            and case == "before_permit"
            and "disconnect" not in self.events
        ):
            reconnect()
            require(send("lookup") == self.ack, "changed_run")
        reply = send(op, **args)
        if op == "complete":
            if case == "after_complete":
                reconnect()
                require(send("lookup") == self.ack, "changed_run")
                reply = send(op, **args)
            if token[0] == 1:
                first["complete"] = reply
            # At the equipment boundary, before injecting a mix-up in transit.
            self.acquisition = digest(reply["raw"])
            if case == "wrong_run":
                self.events.append("foreign_completion")
                return first["complete"]
            if case in ("wrong_file", "wrong_values"):
                raw = first["complete"]["raw"]
                if case == "wrong_values":
                    data = json.loads(reply["raw"])
                    data["readings"] = dict(
                        zip(
                            data["readings"],
                            json.loads(raw)["readings"].values(),
                            strict=True,
                        )
                    )
                    raw = json.dumps(data, sort_keys=True, separators=(",", ":"))
                self.events.append(case)
                reply = {**reply, "raw": raw}
            require(digest(reply["raw"]) == self.acquisition, "wire_digest")
        if op == "permit" and reply["granted"]:
            if token[0] == 1:
                first["permission"] = reply
            if case == "wrong_permit":
                self.events.append("foreign_permit")
                return first["permission"]
        return reply


class Receiver(Store):
    def __init__(self, board, job):
        super().__init__(board.path)
        self.board = board
        self.job = job

    def deliver(self, order, **kw):
        b, j = self.board, self.job
        if j.challenge == "post_lost" and "write_lost" not in j.link.events:
            mode, _ = super().deliver(order, lose_ack=True)
            require(mode == "lost", "duplicate")
            j.link.events.append("write_lost")
            require(b.third_closed.wait(20), "waiting_for_next")
            j.link.events.append("later_closed")
            return mode, None
        mode, ack = super().deliver(order, **kw)
        if j.token[0] == 1 and ack:
            b.first["receipt"] = ack
            b.first_post.set()
        if j.challenge == "wrong_ack":
            require(b.first_post.wait(20), "missing_peer")
            j.link.events.append("foreign_ack")
            ack = b.first["receipt"]
        return mode, ack
