"""H1: one dry carrier, an on-board gripper, a fixed preparation bench and a reader."""

from contextlib import contextmanager
import json
from random import Random
from ...capabilities.v2 import mechanisms, quantity, room
from ...capabilities.v2.station import Bench, Stopped, fingerprint
from .measurement import Rejected, inspect, release, require
from .ports import Store

TARGETS = (150, 200, 350, 420)
FAULTS = (
    "wrong_site",
    "unlocked",
    "wrong_well",
    "uneven",
    "jam",
    "start_lost",
    "late",
    "offline",
    "receipt_lost",
    "gap",
    "spinning",
    "wrong_run",
    "missing_zone",
    "reference",
    "timeout",
    "conflict",
)


class Experiment:
    def __init__(self, step, port, store, seed, target=200, multiplier=2, fault=""):
        if (
            type(seed) is not int
            or type(target) is not int
            or target not in TARGETS
            or type(multiplier) is not int
            or multiplier not in (1, 2)
            or fault not in ("", *FAULTS)
        ):
            raise ValueError("outside H1 profile")
        self.settings = dict(
            seed=seed, target=target, multiplier=multiplier, fault=fault
        )
        self.step, self.port, self.store = step, port, store
        self.timeline = []
        self.phase = "plan"
        self.fault = fault
        self.benches = {}
        self.mobile = self.bench("room")
        self.mobile.order = "H" + fingerprint(self.settings)[:20]
        self.mobile.state["order"] = self.mobile.order
        self.stop = ""
        self.reason = ""

    def bench(self, name):
        seed = self.settings["seed"]
        fault = {
            "wrong_site": "ID01",
            "unlocked": "DOCK05",
            "wrong_well": "VOL07",
            "uneven": "MIX06",
        }.get(self.fault, "")
        s = Bench(
            self.step, seed, name, fault=fault, sink=lambda e: self.record(name, e)
        )
        if name != "room":
            s.order = self.mobile.order
            s.state.update(order=s.order, item=s.item, lot=s.lot)
            s.r = Random(f"{seed}/{name}")
            s.tick = self.mobile.tick
        self.benches[name] = s
        return s

    def record(self, name, event):
        self.log(
            "check",
            bench=name,
            index=event["index"],
            code=event["id"],
            tick=event["clock"],
            ok="change" in event["out"],
        )

    def log(self, event, **fields):
        self.timeline.append(
            dict(seq=len(self.timeline), phase=self.phase, event=event, **fields)
        )

    @contextmanager
    def station(self, name):
        m = self.mobile
        d = m.state
        require(
            d["at"] == "bench"
            and d["braked"]
            and d["locked"]
            and d["locks"]["bench"] == m.order
            and d["slots"]["nest"] == m.item
            and not d["grip"]
            and d["support"],
            "bench",
        )
        self.phase = name
        s = self.bench(name)
        try:
            yield s
        finally:
            m.tick = s.tick

    def tooling(self):
        s = self.mobile
        d = s.state
        if self.fault == "jam":
            with self.station("recovery") as gate:
                gate.unit = "bench"
                mechanisms.recovery(gate)
                d.update(
                    {
                        k: gate.state[k]
                        for k in ("blocked", "quarantine", "queue", "brake")
                    }
                )
                raise Rejected("gate_jam")
        with self.station("tooling") as tool:
            tool.unit = "kit-" + s.serial
            mechanisms.tooling(tool)
            require(tool.state["locked"] and tool.state["probe_depth"] < 0, "wrist")
            d["probe"] = tool.state["wrist"]

    def volume(self):
        s = self.mobile
        d = s.state
        with self.station("volume") as vol:
            vol.unit = d["probe"]
            quantity.volume(
                vol,
                target=d["plan"][1][-1],
                multiplier=self.settings["multiplier"],
            )
            v = vol.state
            require(
                v["well"] == s.item
                and not v["balance_connected"]
                and not v["attached"]
                and not v["valve"],
                "volume",
            )
            d.update(box=v["box"], hole=v["hole"], calibration=v["curve"]["version"])

    def granular(self):
        s = self.mobile
        with self.station("granular") as grain:
            grain.unit = "cup-" + s.serial
            mechanisms.granular(grain)

    def fixture(self):
        # Simulator-only path. These data never enter policy or correction inputs.
        s = self.mobile
        v = self.benches["volume"].state
        g = self.benches["granular"].state
        self.port.call(
            "fixture",
            s.order + "-read",
            volume=v["receiver_ul"] - v["start_ul"],
            mass=g["cup_mg"],
            field=g["field"],
            noise=self.settings["seed"],
            fault=self.fault,
        )

    def put_back(self, cabinet):
        s = self.mobile
        d = s.state
        require(d["released"] == s.item and d["access"] and not d["gate"], "permission")
        room.transfer(s, "reader", "nest")
        room.travel(s, "cabinet", cabinet)
        room.door(s, True)
        room.transfer(s, "nest", "window")
        room.shuttle(s, False)
        room.door(s, False)
        d["cover"] = True
        s.check(
            "NAV03",
            joints=[d["arm"]],
            home=[0],
            load="seated",
            cover=d["cover"],
            latch=d["door_lock"],
            drip=False,
        )
        room.leave(s)
        home = d["home"]
        result = s.check(
            "LOG01",
            item=s.item,
            home=home,
            observed=[d["inventory"][home], home],
            order=s.order,
            locks=d["locks"],
            supported=d["level"] == int(home[1:]),
            withdrawn=d["arm"] == 0,
        )["change"]
        d.update(result, custody=home)
        self.store.returned(s.order, d["returned"])
        self.log("returned", item=d["returned"], home=home)

    def settle(self):
        s = self.mobile
        d = s.state
        if self.fault == "offline":
            self.store = Store(self.store.path)
            self.log("reopen")
        pending = self.store.get(s.order)
        if self.fault == "conflict":
            other = json.loads(pending["raw"])
            other["readings"][s.item + "-0"] += 0.1
            self.store.put(pending["token"], json.dumps(other, sort_keys=True))
        require(
            pending["item"] == s.item
            and pending["raw"] == d["outbox"]["raw"]
            and pending["sha"] == d["outbox"]["sha"],
            "spool_integrity",
        )
        mode, ack = self.store.deliver(s.order, lose_ack=self.fault == "receipt_lost")
        self.log(mode, ack=ack)
        if mode == "lost":
            mode, ack = self.store.deliver(s.order)
            self.log(mode, ack=ack)
        require(ack and ack[0] == pending["token"], "ack_key")
        d["posted"] = s.check(
            "LOG03", outbox=d["outbox"], ack=[s.order, *ack[1:]], posted={}
        )["change"]["posted"]
        self.store.confirm(s.order, ack)
        d["outbox"] = {}
        saved = self.store.get(s.order)
        receipts = {
            "return": saved["returned"],
            "result": saved["receipt"],
            "pack": s.unit,
        }
        d["closed"] = s.check(
            "LOG04",
            order=s.order,
            required=["return", "result", "pack"],
            receipts=receipts,
            pending=[k for k, v in receipts.items() if not v],
            closed=[],
        )["change"]["closed"]
        self.store.close(s.order)
        d["locks"] = dict.fromkeys(d["locks"], "free")
        self.log("closed", order=s.order)

    def collect(self):
        s = self.mobile
        room.travel(s, "cabinet", self.cabinet)
        room.door(s, True)
        room.shuttle(s, True)
        room.transfer(s, "window", "nest")
        room.door(s, False)
        room.travel(s, "bench", 340)

    def seat(self):
        room.travel(self.mobile, "reader", self.reader)
        room.transfer(self.mobile, "nest", "reader")

    def measure(self):
        s = self.mobile
        d = s.state
        self.fixture()
        inspect(s, self.port, self.log)
        self.store.queue(d["outbox"])
        self.log("queued", sha=d["outbox"]["sha"])
        if self.fault == "offline":
            mode, ack = self.store.deliver(s.order, offline=True)
            self.log(mode, ack=ack)

    def process(self):
        s = self.mobile
        d = s.state
        home = room.issue(s)
        d["plan"] = s.check(
            "PLAN01",
            order=s.order,
            revision=1,
            approved=1,
            targets=[
                [s.item, "move", "item", 1],
                [s.item, "volume", "µL", self.settings["target"]],
            ],
            allowed=["move", "volume", "return"],
            finish="return",
        )["change"]["plan"]
        lease = s.check(
            "PLAN02",
            order=s.order,
            route=["lane", "bench"],
            device="reader",
            home=home,
            locks={**d["locks"], "bench": "free"},
            slots=list(d["inventory"]),
        )["change"]
        d.update(locks=lease["locks"], lease=lease["reservation"])
        self.cabinet = s.r.randrange(200, 280)
        self.reader = s.r.randrange(410, 480)
        # Abstract scheduling slots, not elapsed actuator ticks.
        jobs = [
            ["collect", ["arm", "lane"], 5, []],
            ["tooling", ["bench"], 2, ["collect"]],
            ["volume", ["bench"], 4, ["tooling"]],
            ["granular", ["bench"], 3, ["tooling"]],
            ["seat", ["arm", "lane"], 3, ["volume", "granular"]],
            ["measure", ["reader"], 4, ["seat"]],
            ["release", ["reader"], 2, ["measure"]],
            ["return", ["arm", "lane"], 6, ["release"]],
            ["archive", ["spool"], 1, ["return", "measure"]],
        ]
        d["schedule"] = s.check("PLAN05", jobs=jobs, deadline=32)["change"]["slots"]
        stages = {
            "collect": self.collect,
            "tooling": self.tooling,
            "volume": self.volume,
            "granular": self.granular,
            "seat": self.seat,
            "measure": self.measure,
            "release": lambda: release(s, self.port, self.log),
            "return": lambda: self.put_back(self.cabinet),
            "archive": self.settle,
        }
        completed = set()
        require(set(stages) == set(d["schedule"]), "schedule")
        for name, _, _, parents in sorted(jobs, key=lambda row: d["schedule"][row[0]]):
            require(set(parents) <= completed, "dependency")
            self.phase = name
            stages[name]()
            completed.add(name)

    def run(self):
        s = self.mobile
        self.store.begin(s.order, s.item)
        try:
            self.process()
        except Stopped:
            failed = next(b for b in self.benches.values() if b.state["held"])
            self.stop, self.reason = failed.state["halted"], failed.state["reason"]
        except Rejected as exc:
            self.stop = self.reason = str(exc)
        except (ConnectionError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            self.stop, self.reason = "transport", type(exc).__name__
        if self.stop:
            s.state.update(
                held=True,
                braked=True,
                inhibited=True,
                halted=self.stop,
                reason=self.reason,
            )
            self.log("held", stop=self.stop, reason=self.reason)
        return self
