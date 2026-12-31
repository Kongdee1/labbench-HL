"""Independent scene checks. Never export scene truth to the motion planner."""

import math
import numpy as np
from .policy import stations

FREE = {"cross", "side", "rack", "invert"}


class Stop(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise Stop(reason)


def error(body, point):
    return float(np.linalg.norm(body.xpos * 1000 - point))


def angle(body):
    return math.degrees(2 * math.acos(min(1, abs(float(body.xquat[0])))))


def travel(d, task):
    q = d.joint("travel").qpos[0]
    return float(q * 1000 if task == "drawer" else math.degrees(q))


class Audit:
    def __init__(self, m, d, task):
        self.task = task
        self.d = d
        self.events = []
        self.item = None if task == "change" else d.body("item")
        self.stable = 0
        self.carry = False
        self.lift = 0
        self.extent = False
        self.contact_count = 0
        self.closed = False
        self.stowed = set()
        self.sites = stations(task)
        self.returned = 0
        self.dt = m.opt.timestep
        self.ids = {m.geom(i).name: i for i in range(m.ngeom)}
        self.names = {v: k for k, v in self.ids.items()}
        self.pads = {self.ids[k] for k in ("left", "right") if k in self.ids}
        self.allowed = set()

        def allow(a, b):
            self.allowed.add((self.ids[a], self.ids[b]))
            self.allowed.add((self.ids[b], self.ids[a]))

        if task == "change":
            for i in (0, 1):
                for side in (-1, 1):
                    allow(f"head{i}", f"stand{i}_{side}")
                allow(f"head{i}", "adapter")
        else:
            for pad in ("left", "right"):
                allow(pad, "target")
            if task in FREE:
                for i in range(len(self.sites)):
                    allow("target", f"seat{i}")
        self.support = set()
        self.grasped = False
        self.no_grip = 0
        self.clear = False
        self.proofs = 0

    def step(self, move, check_rest):
        d = self.d
        fingers = set()
        support = set()
        for pair in d.contact.geom:
            a, b = map(int, pair)
            if (a, b) not in self.allowed:
                raise Stop("collision:" + self.names[a] + "+" + self.names[b])
            if a in self.pads:
                fingers.add(a)
            if b in self.pads:
                fingers.add(b)
            for g in (a, b):
                if self.names[g].startswith("seat"):
                    support.add(self.names[g])
                if self.names[g].startswith("stand"):
                    support.add(self.names[g])
        if self.task == "change":
            support = {
                f"seat{i}" for i in (0, 1) if {f"stand{i}_-1", f"stand{i}_1"} <= support
            }
        self.support = support
        self.grasped = len(fingers) == 2
        self.contact_count = len(fingers)
        if self.task == "change":
            for i in (0, 1):
                if d.eq_active[i]:
                    require(
                        error(
                            d.body(f"module{i}"),
                            d.body("flange").xpos * 1000 - [0, 0, 85],
                        )
                        <= 2,
                        "unseated_tool",
                    )
            return
        if self.carry:
            self.no_grip = 0 if self.grasped else self.no_grip + 1
            require(self.no_grip * self.dt <= 0.01, "lost_grip")
            if self.task in FREE:
                self.lift = max(self.lift, self.item.xpos[2] * 1000 - self.origin)
                if not support:
                    self.clear = True
                if self.clear and support:
                    require(
                        move.label in ("deliver", "lower")
                        and self.destination in support,
                        "early_contact",
                    )
        if check_rest and move.event == "rest":
            e = error(self.item, move.target)
            v = d.qvel[-6:]
            settled = (
                not fingers
                and self.destination in support
                and e <= 3
                and angle(self.item) <= 5
                and np.linalg.norm(v[:3]) <= 0.003
                and np.linalg.norm(v[3:]) <= 0.1
            )
            self.stable = self.stable + 1 if settled else 0

    def check(self, move):
        d = self.d
        task = self.task
        event = move.event
        if not event:
            return
        row = dict(event=event, s=round(d.time, 4))
        self.events.append(row)
        if event == "grasp":
            require(self.grasped, "no_bilateral_grip")
            self.carry = True
            self.no_grip = 0
            if task in FREE:
                order = {
                    "cross": [1, 2, 1, 0],
                    "side": [1, 0],
                    "rack": [1, 0],
                    "invert": [0],
                }[task]
                self.destination = f"seat{order[self.returned]}"
                self.origin = self.item.xpos[2] * 1000
                self.lift = 0
                self.clear = False
        if event == "rest":
            require(
                self.carry is False
                and move.target == self.sites[int(self.destination[4:])],
                "wrong_destination",
            )
            row.update(
                error_mm=round(error(self.item, move.target), 4),
                offset_mm=(self.item.xpos * 1000 - move.target).round(4).tolist(),
                angle_deg=round(angle(self.item), 3),
                lift_mm=round(float(self.lift), 3),
                stable_s=round(self.stable * self.dt, 4),
            )
            require(self.lift >= (60 if task == "invert" else 25), "short_lift")
            require(self.stable * self.dt >= 0.30, "not_seated")
            self.returned += 1
            self.stable = 0
        if event == "extent":
            pos = (
                math.degrees(math.acos(np.clip(self.item.xmat[8], -1, 1)))
                if task == "invert"
                else travel(d, task)
            )
            row["extent"] = round(pos, 4)
            require(
                pos >= dict(drawer=120, door=55, screw=110, lid=90, invert=175)[task],
                "short_travel",
            )
            if task == "screw":
                rise = float(d.joint("rise").qpos[0] * 1000)
                row["rise_mm"] = round(rise, 4)
                require(rise >= 1.5, "thread")
            self.extent = True
        if event == "closed":
            pos = travel(d, task)
            row["residual"] = round(pos, 4)
            require(
                self.extent and abs(pos) <= (2 if task == "drawer" else 3), "not_closed"
            )
            if move.label == "withdraw":
                require(self.contact_count == 0, "attached")
                self.closed = True
        if task == "change":
            i = move.target[0]
            row["id"] = i
            if event == "follow":
                rise = d.body(f"module{i}").xpos[2] * 1000 - self.sites[i][2]
                row["rise_mm"] = round(float(rise), 3)
                require(d.eq_active[i] and rise >= 50, "tool_check")
                self.proofs += 1
            if event == "parked":
                require(not any(d.eq_active), "locked")
                for j, site in enumerate(self.sites):
                    body = d.body(f"module{j}")
                    require(
                        error(body, site) <= 2
                        and angle(body) <= 3
                        and f"seat{j}" in self.support,
                        "tool_park",
                    )
                self.returned += 1
                self.stowed.add(i)

    def finish(self):
        if self.task in FREE or self.task == "change":
            require(
                self.returned
                == dict(cross=4, side=2, rack=2, invert=1, change=2)[self.task],
                "incomplete",
            )
        if self.task in ("drawer", "door", "lid", "screw", "invert"):
            require(self.extent, "not_opened")
        if self.task == "change":
            require(self.proofs == 4 and self.stowed == {0, 1}, "no_proof")
        if self.task in ("drawer", "door", "lid", "screw"):
            require(self.closed, "no_withdrawal")

    def release(self):
        if self.task in FREE:
            actual = self.item.xpos * 1000
            goal = self.sites[int(self.destination[4:])]
            require(
                self.grasped and np.linalg.norm(actual - goal) <= 3,
                "release_off_target",
            )
        self.carry = False
