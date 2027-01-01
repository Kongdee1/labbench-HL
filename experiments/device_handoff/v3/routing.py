"""Cold spares behind the same logical D01 port. No running action is rerouted."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
import sqlite3
from threading import Barrier, Condition, Event

from ...capabilities.v3.channel import channel
from ...capabilities.v3.run import frozen
from ..v1.measurement import Rejected, require
from ..v1.workflow import Experiment
from ..v2.batch import Line
from ..v2.shared import Board, SCENES

SWITCH = 30
SLOTS = "ABC"


class Reader(Board):
    """One device process and independent lease. The acquisition DB deduplicates actions site-wide."""

    def __init__(self, root, name):
        super().__init__(root / name, 1, "clean")
        self.name = name
        self.path = root

    def request(self, token, op, action, **args):
        with closing(sqlite3.connect(self.path / "rack.sqlite")) as db:
            binding = db.execute(
                "SELECT slot, epoch, job, item FROM routes WHERE job=?", (token[1],)
            ).fetchone()
        require(binding == (self.name, *token), "wrong_route")
        return super().request(token, op, action, **args)


class Dispatch:
    def __init__(self, path, count, spares):
        self.path = Path(path)
        self.path.mkdir(parents=True, exist_ok=False)
        self.slots = [Reader(self.path, k) for k in SLOTS[: spares + 1]]
        with closing(sqlite3.connect(self.path / "rack.sqlite")) as db, db:
            db.execute("""CREATE TABLE routes(
                slot TEXT NOT NULL, epoch INTEGER NOT NULL, job TEXT PRIMARY KEY,
                item TEXT UNIQUE NOT NULL, granted INTEGER NOT NULL, UNIQUE(slot, epoch))""")
        self.count = count
        self.condition = Condition()
        self.arrived = set()
        self.queue = {}
        self.owner = None
        self.current = 0
        self.clock = 0
        self.history = []
        self.first = self.slots[0].first
        self.first_post = Event()
        self.third_closed = Event()

    def ready(self, reader):
        if reader.connection is None or reader.lease.read()[3] != "free":
            return False
        try:
            return reader.pipe.call("ready", "") == ["D01", "R01"]
        except (ConnectionError, OSError, TimeoutError):
            return False

    def enter(self, job):
        with self.condition:
            i = job.index
            job.ready = job.mobile.tick
            self.queue[i] = (job.ready, i)
            self.arrived.add(i)
            self.condition.notify_all()
            if not self.condition.wait_for(
                lambda: len(self.arrived) == self.count
                and self.owner is None
                and min(self.queue.values())[1] == i,
                timeout=45,
            ):
                raise TimeoutError("scheduler")
            del self.queue[i]
            while self.current < len(self.slots):
                rack = self.slots[self.current]
                if self.ready(rack):
                    break
                self.history.append(["unavailable", rack.name, self.clock])
                self.current += 1
            else:
                job.until = max(self.clock, job.ready)
                self.condition.notify_all()
                raise Rejected("blocked")

            s = job.mobile
            require(
                not job.token
                and not job.link.events
                and s.state["slots"]["nest"] == s.item
                and not s.state["grip"]
                and s.state["braked"]
                and s.state["support"],
                "not_waiting",
            )
            job.token = rack.lease.claim(s.order, s.item)
            job.grant = max(self.clock, job.ready)
            with closing(sqlite3.connect(self.path / "rack.sqlite")) as db, db:
                db.execute(
                    "INSERT INTO routes VALUES(?,?,?,?,?)",
                    (rack.name, *job.token, job.grant),
                )
            self.owner = i
            job.link.board = rack
            self.history.append(["grant", rack.name, i, job.grant, *job.token])

    def depart(self, job, hold):
        with self.condition:
            rack = self.slots[self.current]
            require(self.owner == job.index and job.link.board is rack, "owner")
            with rack.io:
                rack.lease.end(job.token, hold)
            job.until = self.clock = job.grant + job.mobile.tick - job.ready
            self.history.append(
                [
                    "hold" if hold else "release",
                    rack.name,
                    job.index,
                    self.clock,
                    *job.token,
                ]
            )
            if hold:
                require(rack.lease.read() == (*job.token, "held"), "isolation")
                self.current += 1
                if self.current < len(self.slots):
                    self.clock += SWITCH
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


# Fault placement is separate from the arbiter, at the same adapter boundary as H2.
EXTRA = ("standby", "offline_b", "busy_b", "blackout_b", "third", "restart_b", "swap_b")


class TrialLine(Line):
    def seat(self):
        self.board.enter(self)
        slot = self.link.board.name
        self.challenge = self.faults.get((slot, self.token[0]), "clean")
        Experiment.seat(self)


@contextmanager
def workers():
    with ExitStack() as stack:
        params = frozen()
        steps = [stack.enter_context(channel(params)) for _ in range(4)]
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=4))

        def play(path, orders, spares=1, scene="clean"):
            if (
                not 2 <= len(orders) <= 4
                or spares not in (0, 1, 2)
                or scene not in (*SCENES, *EXTRA)
                or (scene != "clean" and len(orders) != 4)
                or (scene in EXTRA and spares != (2 if scene == "third" else 1))
            ):
                raise ValueError("profile")
            board = Dispatch(path, len(orders), spares)
            jobs = [TrialLine(steps[i], board, i, cfg) for i, cfg in enumerate(orders)]
            if len({j.mobile.item for j in jobs}) != len(jobs):
                raise ValueError("ambiguous sample")
            with ExitStack() as devices:
                for rack in board.slots:
                    rack.connect()
                    devices.callback(rack.close)
                faults = {("A", 2): "blackout" if scene in EXTRA else scene}
                if scene == "offline_b":
                    board.slots[1].disconnect()
                if scene == "busy_b":
                    board.slots[1].lease.claim("previous", "other")
                if scene in ("third", "blackout_b"):
                    faults["B", 1] = "blackout"
                if scene == "restart_b":
                    faults["B", 1] = "after_start"
                if scene == "swap_b":
                    faults["B", 2] = "wrong_values"
                start = Barrier(len(jobs))
                for j in jobs:
                    j.faults = faults
                futures = [pool.submit(j.launch, start) for j in jobs]
                for f in futures:
                    f.result()
                return jobs

        yield play, steps[0]
