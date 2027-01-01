"""Open-loop moves in mm. No sensor bypass, forced object pose or armed device output."""

from math import ceil, cos, sin, radians
import numpy as np
from .model import DT, HEAD, Y, OFFSET, HEIGHT, HANDLE, TRAVEL, R, DOCK, dims, PARK


class Path:
    def __init__(self, initial):
        self.q = np.array(initial, dtype=float)
        self.phases = []
        self.targets = []

    def add(self, name, go, seconds, rest=0.016):
        go = np.asarray(go, dtype=float)
        start = len(self.targets)
        if not self.phases or self.phases[-1][1] != name:
            self.phases.append([start, name])
        n = max(1, ceil(seconds / DT))
        t = np.linspace(1 / n, 1, n)[:, None]
        self.targets.extend(self.q + (go - self.q) * (t * t * (3 - 2 * t)))
        self.targets.extend([go] * round(rest / DT))
        self.q = go

    def move(
        self, name, xyz=None, gap=None, velocity=365, rest=0.018, pin=None, seconds=None
    ):
        go = self.q.copy()
        if xyz is not None:
            go[1:4] = xyz
        if gap is not None:
            go[4] = gap
        if pin is not None:
            go[0] = pin
        if seconds is None:
            seconds = max(
                0.038,
                1.55 * np.linalg.norm(go[1:4] - self.q[1:4]) / velocity,
                abs(go[4] - self.q[4]) * 0.017,
            )
        self.add(name, go, seconds, rest)

    def wait(self, name, seconds):
        self.add(name, self.q, seconds, 0)

    def rows(self):
        values = np.array(self.targets) * 0.001
        for i, (a, name) in enumerate(self.phases):
            b = self.phases[i + 1][0] if i + 1 < len(self.phases) else len(values)
            for u in values[a:b]:
                yield name, u


def cartridge(p, load):
    x0, x1 = (HANDLE + TRAVEL, HANDLE) if load else (HANDLE, HANDLE + TRAVEL)
    p.move("handle_align", (x0, Y, 13), 5)
    p.move("handle_down", (x0, Y, 0.85))
    p.move("handle_grip", gap=3 + HEAD["toe_in"] - 0.24)
    p.move("insert_sleeve" if load else "extract_sleeve", (x1, Y, 0.85), velocity=125)
    p.move("handle_release", gap=5)
    p.move("handle_up", (x1, Y, 13))
    p.wait("sleeve_rest", 0.060)


def transfer(p, kind, load, offset, fault):
    s, _, _ = dims(kind)
    x, y = offset
    if fault == "offset":
        x += 1.5
    src, dst = ((0, 0), (x, Y + y)) if load else ((0, Y), (0, 0))
    z = DOCK["datum"] * s - 0.16
    clear = 47
    loose = 7.2 * s + 1.02
    grip = 7.2 * s + (0.92 if fault == "gap" else -0.29)
    p.move("clear", (*p.q[1:3], clear), loose)
    p.move("approach", (*src, clear))
    p.move("descend", (*src, z))
    p.move("grasp", gap=grip, rest=0.036)
    p.move("lift", (*src, clear))
    p.move("carry", (*dst, clear))
    p.move("lower", (*dst, z + 0.28))
    p.move("seat", (*dst, z), velocity=14)
    p.move("release", gap=loose)
    p.move("withdraw", (*dst, clear))
    p.wait("free", 0.062)


def flip(p, kind, opening, fault):
    s, _, _ = dims(kind)
    start, end = (0, 109) if opening else (109, 0)
    if opening and fault == "short":
        end = 27
    if not opening and fault == "shim":
        p.move("obstruct", pin=0.22 * s, seconds=0.080)
    pivot = 6.5 * s
    radius = 14.95 * s
    normal = R + s
    sign = -1 if opening else 1

    def point(angle, gap=0.0, dx=0):
        a = radians(angle)
        h = sign * (normal + gap)
        return np.array(
            [
                -OFFSET + dx - (6 if fault == "miss" else 0),
                Y - pivot + radius * cos(a) - h * sin(a),
                radius * sin(a) + h * cos(a) - HEIGHT,
            ]
        )

    safe = point(start, 0.48, -12)

    p.move("align", (*safe[:2], 24))
    p.move("approach", safe)
    p.move("engage", point(start, 0.48))
    p.move("touch", point(start), velocity=20, rest=0.008)
    n = 210
    for u in np.linspace(1 / n, 1, n):
        a = start + (end - start) * (u * u * (3 - 2 * u))
        p.move("pry" if opening else "press", point(a), seconds=DT, rest=0)
    if not opening:
        p.move("press", point(0, -0.72), velocity=10, rest=0.016)
    p.move("unload", point(end, 0.56), velocity=34)
    p.move("exit", point(end, 0.56, -12))
    p.move("retreat", PARK[:3], 5)
    p.wait("held" if opening else "sealed", 0.204)
