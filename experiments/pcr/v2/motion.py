"""Open-loop bench trajectories. No tube pose, hinge or solver state as policy input."""

from math import ceil, radians
import numpy as np
from .model import DT, FROM, TO, TRAVEL, LIMIT, dimensions


def blend(seconds):
    n = ceil(seconds / DT)
    u = np.arange(1, n + 1) / n
    return u**3 * (10 + u * (-15 + 6 * u))


def commands(kind, operation, bias, fault=""):
    """Yield phase, named translational drives and targets in mm at the room cadence."""
    item, t = dimensions(kind)
    s = item["scale"]
    radius = item["diameter"] / 2
    axes = {
        "hand": ("handx", "handy", "handz"),
        "probe": ("probex", "probey", "probez"),
        "jaws": ("jawL", "jawR"),
        "keeper": ("keeperL", "keeperR"),
        "pin": ("pin",),
    }

    def line(stage, name, a, b, speed=TRAVEL["axis_mm_s"], pause=0.026):
        x = np.asarray(a, float)
        d = np.asarray(b, float) - x
        for u in blend(max(0.036, 1.88 * np.linalg.norm(d) / speed)):
            yield stage, axes[name], x + u * d
        yield from wait(stage, pause)

    def wait(stage, duration):
        for _ in range(round(duration / DT)):
            yield stage, (), ()

    def jaw(stage, a, b):
        yield from line(stage, "jaws", (a, a), (b, b), 90, 0.046)

    x, y = TO
    if operation == "place":
        high = TRAVEL["safe_z"]
        grip = radius - 0.46 * s if fault != "gap" else radius + 0.7
        aim = [x + bias[0] + (1.5 if fault == "offset" else 0), y + bias[1]]
        lift = TRAVEL["lift"]
        yield from line("approach", "hand", (*FROM, high), (*FROM, 0))
        yield from jaw("grasp", TRAVEL["finger_open"], grip)
        yield from line("lift", "hand", (*FROM, 0), (*FROM, lift))
        yield from line("carry", "hand", (*FROM, lift), (*aim, lift))
        yield from line("lower", "hand", (*aim, lift), (*aim, 0.38))
        yield from line("seat", "hand", (*aim, 0.38), (*aim, -0.035), 14)
        yield from jaw("release", grip, TRAVEL["finger_open"])
        yield from line("retract", "hand", (*aim, -0.035), (*aim, high))
        yield from line("home", "hand", (*aim, high), (*FROM, high))
        yield from wait("free", 0.066)
        hold = t["shoulder_width"] / 2 + s - 0.32 * s
        yield from line("secure", "keeper", (10 * s,) * 2, (hold,) * 2, 40)
        yield from wait("located", 0.066)
        return
    if operation not in ("open", "close"):
        raise ValueError(operation)
    opening = operation == "open"
    if not opening and fault == "shim":
        yield from line("block", "pin", (-8 * s,), (0.2 * s,), 55)
    home = (x + 14 * s, y, 27 * s)
    theta = radians(LIMIT["hinge_deg"])
    start, end = (0, theta) if opening else (theta, 0)
    if fault == "short" and opening:
        end = radians(28)
    pivot = t["pivot"]
    radius = pivot + t["touch_radius"]
    gap = (t["ball"] + 1.32 * s) * (-1 if opening else 1)

    def point(q):
        return np.array(
            [
                x,
                y - pivot + radius * np.cos(q) - gap * np.sin(q),
                radius * np.sin(q) + gap * np.cos(q),
            ]
        )

    def aside(q):
        p = point(q)
        p[0] = home[0]
        return p

    speed = TRAVEL["probe_mm_s"]
    yield from line("align", "probe", home, aside(start), speed)
    yield from line("insert", "probe", aside(start), point(start), speed)
    for u in blend(max(0.32, 1.88 * radius * abs(end - start) / speed)):
        yield (
            "pry" if opening else "press",
            axes["probe"],
            point(start + (end - start) * u),
        )
    yield from wait("unload", 0.03)
    yield from line("withdraw", "probe", point(end), aside(end), speed)
    yield from line("park", "probe", aside(end), home, speed)
    yield from wait("held" if opening else "sealed", LIMIT["hold_s"])
