"""Axis-aligned sweeps of the stowed MO2 carts. Coordinates in metres."""

from dataclasses import dataclass
from math import ceil, sqrt, isfinite
from functools import lru_cache

from ..v2.scene import DT, SITES

COLUMNS = tuple(SITES.values())
PARK = -3.1
LANE = -1.55
HOME = tuple((x, PARK) for x in COLUMNS)
# includes rear-reaching boom and asymmetric rail, not just the chassis
OUTLINE = (-0.86, -0.77, 0.374, 0.32)
RESERVE = 0.08
SETTLE = 100
MAX_HOLD = 2000


def sweep(a, b):
    x, y, u, v = OUTLINE
    return (
        min(a[0], b[0]) + x,
        min(a[1], b[1]) + y,
        max(a[0], b[0]) + u,
        max(a[1], b[1]) + v,
    )


def conflict(a, b):
    return not (
        a[2] + RESERVE <= b[0]
        or b[2] + RESERVE <= a[0]
        or a[3] + RESERVE <= b[1]
        or b[3] + RESERVE <= a[1]
    )


def route(a, b):
    points = [a, (a[0], LANE), (b[0], LANE), b]
    return [(p, q) for p, q in zip(points, points[1:]) if p != q]


@lru_cache
def duration(a, b):
    distance = max(abs(x - y) for x, y in zip(a, b, strict=True))
    return ceil(max(1.88 * distance / 0.95, sqrt(5.78 * distance / 2.35)) / DT)


@dataclass
class Trip:
    legs: list
    slot: int
    started: int
    segment: int = 0
    step: int = 0
    paused: int = 0

    def advance(self, permit):
        a, b = self.legs[self.segment]
        if not permit:
            # The signal may only hold a cart at a stationary checkpoint.
            if self.step != 0:
                raise ValueError("not a stop line")
            self.paused += 1
            return a, False
        self.step += 1
        n = duration(a, b)
        u = min(self.step / n, 1.0)
        w = u**3 * (10 - 15 * u + 6 * u * u)
        end = self.step == n + SETTLE
        if end:
            self.segment += 1
            self.step = 0
        return tuple(x + (y - x) * w for x, y in zip(a, b)), end


class Arbiter:
    def __init__(self, plans, ready, parallel):
        self.pending = [list(p) for p in plans]
        self.ready = list(ready)
        self.goals = list(HOME)
        self.boxes = [[sweep(p, p)] for p in HOME]
        self.active = {}
        self.parallel = parallel
        self.events = []
        self.stopped = False

    def free(self, i, boxes):
        return all(
            not conflict(x, y)
            for j, other in enumerate(self.boxes)
            if j != i
            for x in boxes
            for y in other
        )

    def refresh(self, encoders):
        """Only release space behind measured progress on a monotone, stowed leg."""
        for i, trip in self.active.items():
            a, b = trip.legs[trip.segment]
            measured = tuple(map(float, encoders[2 * i : 2 * i + 2]))
            if len(measured) != 2 or any(
                not isfinite(x) or x < min(lo, hi) - 0.001 or x > max(lo, hi) + 0.001
                for x, lo, hi in zip(measured, a, b)
            ):
                raise ValueError("off route")
            self.boxes[i] = [sweep(measured, b)] + [
                sweep(*leg) for leg in trip.legs[trip.segment + 1 :]
            ]

    def admit(self, t):
        if self.stopped:
            return
        for i in sorted(range(3), key=lambda j: (self.ready[j], j)):
            if i in self.active or not self.pending[i] or self.ready[i] > t:
                continue
            if self.active and not self.parallel:
                return
            slot = self.pending[i][0]
            target = HOME[i] if slot < 0 else (COLUMNS[slot], 0.0)
            legs = route(self.goals[i], target)
            boxes = [sweep(a, b) for a, b in legs]
            if not self.free(i, boxes):
                continue
            self.events.append(
                dict(t=t, event="grant", cart=i, slot=slot, wait=t - self.ready[i])
            )
            self.boxes[i] = boxes
            self.active[i] = Trip(legs, slot, t)
            self.pending[i].pop(0)

    def arrived(self, t, i, encoder):
        trip = self.active[i]
        a, b = trip.legs[trip.segment - 1]
        if max(abs(encoder[k] - b[k]) for k in (0, 1)) > 0.0006:
            raise ValueError("encoder")
        if trip.segment == len(trip.legs):
            self.goals[i] = b
            self.boxes[i] = [sweep(b, b)]
            self.ready[i] = t + 250
            self.events.append(
                dict(
                    t=t,
                    event="park" if trip.slot < 0 else "dock",
                    cart=i,
                    slot=trip.slot,
                )
            )
            del self.active[i]
