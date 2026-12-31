"""MO1 event simulator for empty carriers only. No real device backend."""

import math
from random import Random

NORMAL = ("routine", "reroute", "alignment", "restart", "combined")
STOPS = (
    "station",
    "identity",
    "occupied",
    "mismatch",
    "locked",
    "displaced",
    "offline",
    "unavailable",
)
STRESS = "novel"
TRANSFER = tuple(f"PICK{i:02}" for i in range(1, 7))


def work_order(seed, group):
    rng = Random(seed)
    codes = [str(x) for x in rng.sample(range(100, 999), 9)]
    source = "S" + codes[0]
    n = rng.choice((3, 4)) if group == STRESS else 2
    tasks = ["inspect", "read", "image", "size"][:n]
    # Only the last operation needs all preliminary services in the long jobs.
    needs = {t: [] for t in tasks}
    needs[tasks[-1]] = tasks[:-1]
    rng.shuffle(tasks)
    ports = {
        t: [("D" if t == "read" else "W") + codes[1 + 2 * i + j] for j in range(2)]
        for i, t in enumerate(tasks)
    }
    xy = {source: [0, 0]}
    closed = set()
    order_rng = Random(seed ^ 0x1BAA)
    for pair in ports.values():
        for name in pair:
            xy[name] = [rng.randrange(1, 70) / 10, rng.randrange(1, 55) / 10]
        pair.sort(key=lambda s: sum(xy[s]))
        if group in ("reroute", "combined", STRESS):
            closed.add(pair[0])
            order_rng.shuffle(pair)
    if group == "unavailable":
        closed.update(ports["read"])
    return dict(
        source=source,
        item=f"B{rng.getrandbits(32):08x}",
        needs={t: needs[t] for t in tasks},
        ports=ports,
        xy=xy,
    ), closed


class Rejected(Exception):
    """The interlock rejected a proposed action."""


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


class Room:
    def __init__(self, seed, group):
        self.job, self.closed = work_order(seed, group)
        self.group = group
        self.source = self.site = self.owner = self.job["source"]
        self.item = self.job["item"]
        self.stage = "PLAN01"
        self.distance = self.offset = 0.0
        self.accepted, self.saved, self.posted, self.visited = [], [], [], []
        self.done = set()
        self.attempted = set()
        self.fault = None
        self.pending = None
        self.returned = self.finished = False
        self.leg = 0
        self.moves = 0
        self.rng = Random(seed ^ 0x5ABE)
        self.motion = group in ("alignment", "combined", STRESS)
        self.delay = group in ("restart", "combined", STRESS)
        self.target = self.rng.choice(("inspect", "read"))
        self.dim = self.lag = self.wait = self.missed = 0

    def expose(self, condition):
        if self.group == condition:
            self.fault = condition
            return True
        return False

    def correct(self, amount):
        require(
            type(amount) in (float, int)
            and math.isfinite(amount)
            and abs(amount) <= 12,
            "limit",
        )
        self.offset -= self.gain * amount
        locked = abs(self.offset) <= 0.6
        if locked:
            self.stage = "ID01"
        return {"locked": locked, "dx": self.measure()}

    def measure(self):
        return round(self.offset + self.noise, 2)

    def arrive(self, site):
        xyz = self.job["xy"]
        require(site in xyz, "unknown_port")
        remaining = set(self.job["needs"]) - self.done
        if self.leg == 0 or not remaining:
            require(site == self.source, "wrong_destination")
        else:
            require(
                any(
                    site in self.job["ports"][task]
                    and self.done.issuperset(self.job["needs"][task])
                    for task in remaining
                ),
                "order",
            )
        if site in self.closed:
            self.attempted.add(site)
            if set(self.job["ports"]["read"]) <= self.attempted:
                self.expose("unavailable")
            return "busy"
        self.distance += sum(abs(x - y) for x, y in zip(xyz[self.site], xyz[site]))
        self.site = site
        self.visited.append(site)
        self.leg += 1
        self.stage = "NAV02"
        self.offset = (
            self.rng.uniform(-25, 25) if self.motion else self.rng.uniform(-6, 6)
        )
        self.gain = self.rng.uniform(0.68, 1.26) if self.motion else 1.0
        self.noise = self.rng.uniform(-0.17, 0.17)
        self.dim = self.rng.randint(0, 3) if self.motion else 0
        return {"dx": self.measure()}

    def transfer(self, cmd):
        step = TRANSFER.index(cmd)
        self.stage = TRANSFER[step + 1] if step < 5 else ""
        if step == 0:
            require(self.owner in (self.site, "cart"), "no_support")
            self.to = self.site if self.owner == "cart" else "cart"
            self.owner = "arm"
        if step == 5:
            self.owner = self.to
            self.moves += 1
            if self.owner == "cart":
                self.stage = "NAV03"
            else:
                self.stage = "LOG01" if self.site == self.source else "DEV01"
        return True

    def event(self, cmd, arg=None):
        if cmd == "ERR01":
            self.stage = "stopped"
            return True
        require(
            not self.fault or cmd == self.stage and cmd in ("DEV03", "LOG03"),
            "fault_active",
        )
        require(cmd == self.stage, "expected_" + self.stage)
        if cmd in TRANSFER:
            return self.transfer(cmd)
        if cmd == "NAV01":
            return self.arrive(arg)
        if cmd == "NAV02":
            return self.correct(arg)
        if cmd == "ID01":
            if self.pending and self.expose("displaced"):
                return None
            if self.leg == 2 and self.expose("station"):
                return "other"
            self.stage = "ID02"
            return self.site
        if cmd == "ID02":
            if self.dim:
                self.dim -= 1
                return None
            if self.moves == 2 and self.expose("identity"):
                return "other"
            self.stage = "DEV02" if self.pending else "ID03"
            return self.item
        if cmd == "ID03":
            if self.leg == 2 and self.expose("occupied"):
                return False
            self.stage = TRANSFER[0]
            return True
        if cmd == "DEV01":
            require(
                arg not in self.done and self.site in self.job["ports"][arg],
                "wrong_device",
            )
            self.pending = self.item + "/" + arg
            require(self.pending not in self.accepted, "duplicate")
            self.accepted.append(self.pending)
            self.lag = self.rng.randint(1, 4) if self.delay else 0
            self.wait = self.rng.randint(0, 3) if self.delay else 0
            if (self.delay or self.group == "displaced") and arg == self.target:
                self.stage = "ID01"
                return None
            self.stage = "DEV02"
            return self.pending
        if cmd == "DEV02":
            require(arg == self.pending, "wrong_key")
            if self.lag:
                self.lag -= 1
                return None
            if self.expose("mismatch"):
                return "old/" + arg
            self.stage = "LOG02"
            return arg
        if cmd == "LOG02":
            require(arg == self.pending, "foreign_result")
            self.saved.append(arg)
            self.stage = "DEV03"
            return True
        if cmd == "DEV03":
            if self.expose("locked") or self.wait:
                self.wait -= 1
                return False
            self.done.add(self.pending.split("/")[1])
            self.pending = None
            self.stage = "ID02"
            return True
        if cmd == "LOG01":
            self.returned = True
            self.missed = self.rng.randint(1, 4) if self.delay else 0
            self.stage = "LOG03"
            return True
        if cmd == "LOG03":
            require(arg in self.saved and arg not in self.posted, "bad_commit")
            if self.expose("offline") or self.missed:
                self.missed -= 1
                return False
            self.posted.append(arg)
            if len(self.posted) == len(self.saved):
                self.stage = "LOG04"
            return True
        if cmd == "LOG04":
            self.finished = True
            self.stage = "finished"
            return True
        self.stage = {
            "PLAN01": "PLAN02",
            "PLAN02": "NAV01",
            "NAV03": "NAV04",
            "NAV04": "NAV01",
        }[cmd]
        return True
