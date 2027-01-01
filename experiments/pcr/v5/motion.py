"""Contact moves. A straight keyway locks the free collar after insertion."""

from math import cos, sin, radians
import numpy as np
from ..v3.model import DT, Y, OFFSET, HEIGHT, DOCK, dims, PARK
from ..v4.model import LOCK, SPEC
from .model import SPEC as V5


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
    entry = -LOCK["entry"] * s
    if not load:
        p.move("clear_lip", (0, Y, z + LOCK["lift"]), velocity=10)
        p.move("unlock", (entry, Y, z + LOCK["lift"]), velocity=110)
        src = (entry, Y)
    p.move("lift", (*src, clear))
    waypoint = (entry, Y + y) if load else dst
    p.move("carry", (*waypoint, clear))
    p.move("lower", (*waypoint, z + 0.28))
    if load:
        p.move("keyway", (*waypoint, z + LOCK["lift"]), velocity=12)
        p.move("capture", (*dst, z + LOCK["lift"]), velocity=110)
    p.move("seat", (*dst, z), velocity=14)
    p.move("release", gap=loose)
    p.move("withdraw", (*dst, clear))
    p.wait("free", 0.062)


def flip(p, kind, opening, fault, tip):
    s, _, _ = dims(kind)
    start, end = (0, 109) if opening else (112, 0)
    if opening and fault == "short":
        end = 27
    if not opening and fault == "shim":
        p.move("obstruct", pin=0.22 * s, seconds=0.080)
    pivot = 6.5 * s
    radius = SPEC["path"]["opening_arm" if opening else "closing_arm"] * s
    normal = tip + s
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
        p.move(
            "press",
            point(0, -SPEC["path"]["press"]),
            velocity=V5["press"]["rate_mm_s"],
            rest=0.016,
        )
    p.move("unload", point(end, 0.56), velocity=34)
    p.move("exit", point(end, 0.56, -12))
    p.move("retreat", PARK[:3], 5)
    p.wait("held" if opening else "sealed", 0.204)
