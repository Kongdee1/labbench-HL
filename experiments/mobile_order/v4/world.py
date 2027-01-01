"""One authoritative 2 ms clock. Coroutines issue actuator targets and wait for measured transitions."""

from functools import lru_cache
from itertools import combinations
from math import ceil, sqrt
import numpy as np
import mujoco as mj
from ..v3.traffic import HOME, OUTLINE, Arbiter, Trip, route, sweep
from .model import DT, HIGH, HOME_ARM, OPEN, SIDE, SPEC, X, Y, Z, model

BUDGET = 200000


class Interlock(Exception):
    pass


def demand(condition, reason):
    if not condition:
        raise Interlock(reason)


@lru_cache(maxsize=256)
def curve(start, end, speeds):
    a = np.asarray(start)
    delta = np.asarray(end) - a
    n = ceil(
        max(0.08, 1.88 * max(abs(delta) / speeds), sqrt(5.78 * max(abs(delta)) / 2.35))
        / DT
    )
    u = np.arange(1, n + 1)[:, None] / n
    return a + delta * u**3 * (10 - 15 * u + 6 * u * u)


class World:
    def __init__(self, layout, record=False):
        self.layout = tuple(layout)
        self.m, self.xml = model(self.layout)
        self.d = mj.MjData(self.m)
        self.names = [self.m.geom(k).name for k in range(self.m.ngeom)]
        self.ctrl = self.d.ctrl.reshape(3, 7)
        self.encoder = self.d.sensordata.reshape(3, 7)
        for i, p in enumerate(HOME):
            self.ctrl[i] = (*p, *HOME_ARM)
        self.bodies = [self.d.body(f"load{k}") for k in range(len(layout))]
        self.trace = []
        self.paths = Arbiter([[], [], []], [0] * 3, True)
        self.docks = [None] * 3
        self.seats = [seat for seat, case in layout]
        self.busy = set()
        self.waiting = {}
        self.allowed = set()
        self.carry = {}
        self.closing = {}
        self.bases = {}
        self.offset = 0.0
        self.fmin = None
        self.t = 0
        self.record = record
        self.frames = []
        self.state = np.empty((BUDGET + 1, 3, 4))
        self.errors = []
        self.contacts = set()
        self.moves = []
        self.hold = False
        self.blocker = None
        self.service_peak = 0.0
        self.fault = None
        self.refresh_pairs()
        # Settle at rest. The experiment epoch starts after this common initialization.
        mj.mj_step(self.m, self.d, nstep=100)
        self.observe()
        self.frame()

    def tick(self, event, cart=None, **info):
        self.trace.append(dict(t=self.t, event=event, cart=cart, **info))
        if self.record:
            self.frame()

    def frame(self):
        if self.record and (not self.frames or self.frames[-1][0] != self.t):
            self.frames.append((self.t, self.d.qpos.copy()))

    def refresh_pairs(self):
        self.support = []
        self.allowed = set()

        def pair(a, b):
            i = self.m.geom(a).id
            j = self.m.geom(b).id
            return (min(i, j), max(i, j))

        for k, seat in enumerate(self.seats):
            base = ("case" if self.layout[k][1] else "grip") + str(k)
            places = seat if isinstance(seat, tuple) else (seat,)
            supports = {pair(base, p) for p in places}
            self.allowed.update(supports)
            self.support.append(supports)
            if isinstance(seat, str):
                self.bases[k] = self.d.geom(seat).xpos
        self.fingers = {}
        for i, k in self.busy:
            grips = tuple(pair(f"grip{k}", s + str(i)) for s in ("left", "right"))
            self.allowed.update(grips)
            self.fingers[i] = grips

    def observe(self):
        self.state[self.t] = self.encoder[:, :4]
        self.contacts = {
            (a, b) if a < b else (b, a) for a, b in self.d.contact.geom.tolist()
        }
        bad = self.contacts - self.allowed
        if bad:
            self.fault = sorted((self.names[a], self.names[b]) for a, b in bad)
            raise Interlock("collision")
        for k, body in enumerate(self.bodies):
            demand(body.xmat[8] > 0.998 and body.xpos[2] > Z - 0.001, "tilt_or_drop")
            if isinstance(self.seats[k], str):
                if not self.support[k] <= self.contacts:
                    i = self.closing.get(k)
                    demand(
                        i is not None
                        and all(p in self.contacts for p in self.fingers[i]),
                        "lost_support",
                    )
                x, y, _ = body.xpos
                a, b, _ = self.bases[k]
                err = (x - a) ** 2 + (y - b) ** 2
                self.offset = max(self.offset, err)
                demand(err < 0.004**2, "slip")
        for i, k in self.carry.items():
            left, right = self.fingers[i]
            demand(left in self.contacts and right in self.contacts, "lost_grip")

    def step(self):
        demand(self.t < BUDGET, "budget")
        mj.mj_step(self.m, self.d)
        self.t += 1
        self.observe()
        if self.record and self.t % 20 == 0:
            self.frame()
        if (
            self.t % 10 == 0
            and self.paths.active
            and all(p.segment < len(p.legs) for p in self.paths.active.values())
        ):
            self.paths.refresh(self.encoder[:, :2].ravel())

    def run(self, actors):
        active = list(actors)
        try:
            while active:
                active = [a for a in active if next(a, False)]
                if active:
                    self.step()
        except (Interlock, ValueError) as exc:
            self.errors.append(str(exc))
            self.tick("trip", reason=str(exc), contact=self.fault)
        self.frame()

    def wait(self, n):
        for _ in range(n):
            yield True

    def stowed(self, i):
        return max(abs(self.encoder[i, 2:] - HOME_ARM)) < 0.0006 and not any(
            c == i for c, k in self.busy
        )

    def drive(self, i, site, *, slow=False, signal=None):
        demand(self.stowed(i) and i not in self.paths.active, "unfolded_departure")
        target = HOME[i] if site < 0 else (X[site], 0.0)
        legs = route(self.paths.goals[i], target)
        demand(legs, "empty_route")
        boxes = [sweep(*leg) for leg in legs]
        request = (self.t, i)
        self.waiting[i] = (request, boxes)
        while True:
            if self.hold:
                return
            feasible = [
                req for c, (req, b) in self.waiting.items() if self.paths.free(c, b)
            ]
            if self.t % 10 == 0 and feasible and min(feasible) == request:
                break
            yield True
        del self.waiting[i]
        trip = Trip(legs, site, self.t)
        self.paths.boxes[i] = boxes
        self.paths.active[i] = trip
        self.docks[i] = None
        self.tick(
            "withdraw" if slow else "depart", i, slot=site, wait=self.t - request[0]
        )
        for j, (a, b) in enumerate(legs):
            if j == 1 and signal:
                yield from signal(i)
                if self.hold:
                    return
            if slow:
                speed = SPEC["service_drive_mm_s"] / 1000
                for ctrl in curve(a, b, (speed, speed)):
                    self.ctrl[i, :2] = ctrl
                    yield True
                    self.service_peak = max(
                        self.service_peak,
                        float(
                            np.linalg.norm(
                                self.state[self.t, i, :2]
                                - self.state[self.t - 1, i, :2]
                            )
                        )
                        / DT,
                    )
                yield from self.wait(100)
                trip.segment += 1
            else:
                while trip.segment == j:
                    ctrl, end = trip.advance(True)
                    self.ctrl[i, :2] = ctrl
                    yield True
            demand(np.max(abs(self.encoder[i, :2] - b)) < 0.0006, "drive_tracking")
        del self.paths.active[i]
        self.paths.goals[i] = target
        self.paths.boxes[i] = [sweep(target, target)]
        self.docks[i] = site
        self.tick("park" if site < 0 else "dock", i, slot=site)

    def motion(self, i, x=None, y=None, z=None, gap=None):
        demand(
            self.docks[i] is not None
            and self.docks[i] >= 0
            and i not in self.paths.active,
            "undocked",
        )
        start = tuple(self.ctrl[i, 2:])
        end = tuple(a if b is None else b for a, b in zip(start, (x, y, z, gap, gap)))
        limits = self.m.actuator_ctrlrange[7 * i + 2 : 7 * i + 7]
        demand(np.all(end >= limits[:, 0]) and np.all(end <= limits[:, 1]), "stroke")
        demand(0 <= end[0] <= SIDE and 0 <= end[1] <= Y, "workspace")
        if start != end:
            for command in curve(start, end, (0.60, 0.65, 0.34, 0.15, 0.15)):
                self.ctrl[i, 2:] = command
                yield True
            yield from self.wait(80)
        demand(max(abs(self.encoder[i, 2:5] - end[:3])) < 0.0006, "arm_tracking")

    def force(self, i):
        f = np.zeros(6)
        totals = [0.0, 0.0]
        pairs = self.fingers[i]
        for index, pair in enumerate(self.d.contact.geom.tolist()):
            key = tuple(sorted(pair))
            if key in pairs:
                mj.mj_contactForce(self.m, self.d, index, f)
                totals[pairs.index(key)] += float(f[0])
        return min(totals)

    def transfer(self, i, k, to):
        site = self.docks[i]
        src = self.seats[k]
        allowed = {
            f"nest{i}": (0.0, 0.0),
            f"side{i}": (SIDE, 0.0),
            f"pad{site}": (0.0, Y),
        }
        if site == 1:
            allowed["spent"] = (SIDE, Y)
        demand(
            src in allowed and to in allowed and src != to and to not in self.seats,
            "seat",
        )
        demand(self.support[k] <= self.contacts, "missing")
        case = self.layout[k][1]
        low = 0.857 + (0.04 if case else 0)
        self.busy.add((i, k))
        self.refresh_pairs()
        self.tick("reach", i, load=k, src=src, to=to)
        yield from self.motion(i, *allowed[src], HIGH)
        yield from self.motion(i, z=low)
        self.closing[k] = i
        yield from self.motion(i, gap=0.027)
        yield from self.motion(i, gap=0.0238)
        del self.closing[k]
        force = self.force(i)
        demand(force > 0.1, "no_grip")
        self.fmin = force if self.fmin is None else min(force, self.fmin)
        self.carry[i] = k
        self.seats[k] = (src, to)
        self.refresh_pairs()
        self.tick("grip", i, load=k, force=round(force, 4))
        yield from self.motion(i, z=HIGH)
        demand(self.bodies[k].xpos[2] > 0.96, "lift")
        self.tick("lift", i, load=k)
        yield from self.motion(i, *allowed[to])
        yield from self.motion(i, z=low + 0.002)
        yield from self.motion(i, z=low - 0.00003)
        demand(self.force(i) > 0.01, "lost_grip")
        del self.carry[i]
        self.seats[k] = to
        self.refresh_pairs()
        demand(self.support[k] <= self.contacts, "no_landing")
        self.tick("land", i, load=k, to=to)
        yield from self.motion(i, gap=OPEN)
        self.busy.remove((i, k))
        self.refresh_pairs()
        yield from self.motion(i, z=HIGH)
        body = self.bodies[k]
        error = float(np.linalg.norm(body.xpos[:2] - self.d.geom(to).xpos[:2]) * 1000)
        demand(
            error < 4
            and np.linalg.norm(body.cvel) < 0.01
            and self.support[k] <= self.contacts,
            "unstable",
        )
        self.moves.append(
            dict(t=self.t, cart=i, load=k, src=src, to=to, mm=round(error, 5))
        )
        self.tick("settled", i, load=k, to=to, mm=round(error, 5))
        yield from self.motion(i, 0.0, 0.0, HIGH, OPEN)
        demand(self.stowed(i), "unretracted")
        self.tick("stow", i, load=k)

    def report(self):
        path = self.state[: self.t + 1]
        lo = path[:, :, :2] + OUTLINE[:2]
        hi = path[:, :, :2] + OUTLINE[2:]
        hi[:, :, 1] = np.maximum(hi[:, :, 1], path[:, :, 1] + path[:, :, 3] + 0.10)
        gaps = np.minimum.reduce(
            [
                np.linalg.norm(
                    np.maximum(0, np.maximum(lo[:, i] - hi[:, j], lo[:, j] - hi[:, i])),
                    axis=1,
                )
                for i, j in combinations(range(3), 2)
            ]
        )
        extended = path[:, :, 3] > 0.32
        if not np.isfinite(path).all() or np.min(gaps) < 0.05:
            self.errors.append("clearance")
        moving = np.max(np.abs(np.diff(path[:, :, :2], axis=0)), axis=2) > 0.00001
        if (moving & extended[1:]).any():
            self.errors.append("drive_unfolded")
        simultaneous = extended.sum(axis=1)
        if self.service_peak > SPEC["service_drive_mm_s"] / 1000:
            self.errors.append("service_speed")
        return dict(
            steps=self.t,
            seconds=round(self.t * DT, 3),
            min_mm=round(float(np.min(gaps)) * 1000, 4),
            service_mm_s=round(self.service_peak * 1000, 4),
            peak=int(simultaneous.max()),
            triple_s=round(float(np.count_nonzero(simultaneous == 3) * DT), 3),
            overlap_s=round(float(np.count_nonzero(simultaneous >= 2) * DT), 3),
            offset_mm=round(sqrt(self.offset) * 1000, 5),
            grip_N=self.fmin,
            max_mm=max((m["mm"] for m in self.moves), default=0),
            moves=self.moves,
            issues=self.errors,
            events=self.trace,
            seats=self.seats,
            layout=self.layout,
        )
