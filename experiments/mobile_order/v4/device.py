"""Rendezvous with H3. Only the physical clock can advance a waiting device or vehicle."""

from contextlib import ExitStack, contextmanager
from queue import Queue
from threading import Thread
from pathlib import Path
from tempfile import TemporaryDirectory

from ...device_handoff.v1.workflow import Experiment
from ...device_handoff.v1.ports import Store
from ...device_handoff.v1.measurement import Rejected, require
from ...device_handoff.v2.batch import Line
from ...device_handoff.v2.shared import Adapter, Receiver, SCENES
from ...device_handoff.v3.routing import Dispatch, EXTRA, SWITCH
from .world import demand


class Port(Adapter):
    def call(self, op, action, **args):
        self.job.pause(op)
        offset = len(self.events)
        try:
            return super().call(op, action, **args)
        finally:
            if "disconnect" in self.events[offset:]:
                self.job.pause("restart" if self.board.connection else "blackout")


class Sink(Receiver):
    def deliver(self, order, **kw):
        j = self.job
        if j.challenge == "post_lost" and "write_lost" not in j.link.events:
            # H2's lost write, with a cooperative wait instead of a wall-clock timeout.
            mode, _ = Store.deliver(self, order, lose_ack=True)
            require(mode == "lost", "duplicate")
            j.link.events.append("write_lost")
            j.pause("deferred")
            require(self.board.third_closed.is_set(), "waiting_for_next")
            j.link.events.append("later_closed")
            return mode, None
        return super().deliver(order, **kw)


class Cancelled(Exception):
    pass


class Order(Line):
    """Keep the original program stack, transactions and rejection paths intact."""

    def __init__(self, step, board, index, settings, faults):
        super().__init__(step, board, index, settings)
        self.port = self.link = Port(board, self)
        self.store = Sink(board, self)
        self.faults = faults
        self.up = Queue()
        self.down = Queue()
        self.worker = Thread(target=self.produce, daemon=True)
        self.done = False
        self.assigned = None
        self.load = None

    def produce(self):
        try:
            self.run()
            self.board.finish(self)
        except Cancelled:
            return
        except Exception as exc:
            self.up.put(exc)
        else:
            self.up.put("end")

    def pause(self, op):
        self.up.put(op)
        command = self.down.get()
        if command is None:
            raise Cancelled
        if command == "block":
            raise Rejected("blocked")

    def advance(self, command="go"):
        demand(not self.done, "finished_order")
        if command == "begin":
            self.worker.start()
        else:
            self.down.put(command)
        op = self.up.get(timeout=60)
        if isinstance(op, Exception):
            raise op
        self.done = op == "end"
        return op

    def seat(self):
        self.ready = self.mobile.tick
        self.pause("waiting")
        self.board.enter(self)
        self.challenge = self.faults.get((self.link.board.name, self.token[0]), "clean")
        self.pause("grant")
        Experiment.seat(self)

    def put_back(self, cabinet):
        self.pause("release_gate")
        super().put_back(cabinet)
        self.pause("returned")


@contextmanager
def prepare(step, settings, scene="clean", first="clean"):
    if (
        scene not in (*SCENES, *EXTRA)
        or scene == "third"
        or first not in ("clean", "blackout", "after_start")
    ):
        raise ValueError("one spare")
    with TemporaryDirectory() as folder, ExitStack() as stack:
        board = Dispatch(Path(folder) / "rack", len(settings), 1)
        for rack in board.slots:
            rack.connect()
            stack.callback(rack.close)
        if scene == "offline_b":
            board.slots[1].disconnect()
        if scene == "busy_b":
            board.slots[1].lease.claim("previous", "other")
        faults = {("A", 1): first, ("A", 2): "blackout" if scene in EXTRA else scene}
        if scene == "blackout_b":
            faults["B", 1] = "blackout"
        if scene == "restart_b":
            faults["B", 1] = "after_start"
        if scene == "swap_b":
            faults["B", 2] = "wrong_values"
        jobs = [Order(step, board, i, s, faults) for i, s in enumerate(settings)]
        demand(len({j.mobile.item for j in jobs}) == len(jobs), "duplicate_load")
        queue = []
        try:
            for j in jobs:
                if j.advance("begin") == "waiting":
                    board.arrived.add(j.index)
                    board.queue[j.index] = (j.ready, j.index)
                    queue.append(j)
            yield jobs, sorted(queue, key=lambda j: (j.ready, j.index))
        finally:
            for j in jobs:
                if j.worker.is_alive():
                    j.down.put(None)
                    j.worker.join(5)


# Simulated dwell times in 2 ms steps, not manufacturer timings.
LATENCY = {
    "fixture": 50,
    "start": 75,
    "complete": 750,
    "permit": 100,
    "lookup": 75,
    "restart": 500,
    "blackout": 750,
}


def serve(w, j, i, k):
    """One lease covers outbound, physical installation, service and verified return."""
    board = j.board
    m = j.mobile
    j.assigned = i
    j.load = k

    def log(event, **data):
        w.tick(
            event,
            i,
            order=m.order,
            load=k,
            slot=j.link.board.name if j.token else "",
            **data,
        )

    if board.current > 0:
        for r in board.slots[: board.current]:
            if r.lease.read()[-1] == "held":
                demand(f"pad{2+board.slots.index(r)}" in w.seats, "missing_quarantine")
        yield from w.wait(SWITCH)
    op = j.advance()
    if op == "end":
        demand(j.stop == "blocked" and not j.token, "wrong_refusal")
        log("blocked")
        return
    demand(op == "grant" and j.token[1:] == (m.order, m.item), "binding")
    slot = 2 + board.current
    pad = f"pad{slot}"
    origin = w.seats[k]
    demand(w.layout[k][0] == origin and not w.layout[k][1], "wrong_carrier")
    log("grant", epoch=j.token[0], item=m.item)
    if origin == "pad1":
        yield from w.drive(i, 1)
        yield from w.transfer(i, k, f"side{i}")
    seat = w.seats[k]
    yield from w.drive(i, slot)
    yield from w.transfer(i, k, pad)
    demand(w.support[k] <= w.contacts and w.seats[k] == pad, "unseated")
    log("seated")
    op = j.advance()
    while op in LATENCY:
        demand(j.link.board.lease.read() == (*j.token, "busy"), "lost_lease")
        log(op)
        yield from w.wait(LATENCY[op])
        op = j.advance()
    if op == "end":
        demand(j.stop and j.link.board.lease.read() == (*j.token, "held"), "unsecured")
        log("isolate", reason=j.stop)
        return
    demand(
        op == "release_gate"
        and m.state["released"] == m.item
        and m.state["access"]
        and not m.state["gate"],
        "permission",
    )
    log("released")
    yield from w.transfer(i, k, seat)
    if origin == "pad1":
        yield from w.drive(i, 1)
        yield from w.transfer(i, k, origin)
    yield from w.drive(i, -1)
    demand(
        w.seats[k] == origin
        and w.support[k] <= w.contacts
        and j.advance() == "returned",
        "return",
    )
    log("returned")
    op = j.advance()
    if op == "deferred":
        log(op)
        return
    demand(op == "end", "archive")
    log("rejected" if j.stop else "closed", reason=j.stop)


def batch(w, queue):
    available = []
    deferred = []
    for k, j in enumerate(queue):
        yield from w.wait(max(0, j.ready - w.t))
        i = k if k < 3 else available[0] if available else 0
        yield from serve(w, j, i, k)
        if not j.done:
            deferred.append(j)
        if w.docks[i] == -1 and not j.stop:
            available.append(i)
        if j.board.third_closed.is_set():
            for prev in deferred:
                demand(prev.advance() == "end" and not prev.stop, "deferred")
                w.tick(
                    "closed",
                    prev.assigned,
                    order=prev.mobile.order,
                    slot=prev.link.board.name,
                    load=prev.load,
                )
            deferred.clear()
    demand(not deferred, "missing_receipt")
