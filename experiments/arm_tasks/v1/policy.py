"""Dry work orders. All distances in mm, angles in degrees. No simulator imports."""

from dataclasses import dataclass
from math import sin, cos, radians, ceil, dist, isfinite

TASKS = ("cross", "side", "change", "drawer", "door", "screw", "lid", "invert", "rack")
OPEN = 58
CLOSE = 31


@dataclass(frozen=True)
class Move:
    label: str
    tip: tuple
    angle: float = 0
    gap: float = OPEN
    event: str = ""
    target: tuple = ()


def guard(*, ready, estop, clear, identity, expected, fresh, mass_g):
    if estop is not False:
        return "estop"
    if ready is not True or clear is not True or fresh is not True:
        return "interlock"
    if not identity or identity != expected:
        return "identity"
    if not isfinite(mass_g) or not 0 < mass_g <= 800:
        return "overload"
    return "ok"


def held(gap, forces):
    return (
        32 < gap < 38
        and len(forces) == 2
        and all(0.5 < abs(f) <= 6.001 for f in forces)
    )


def lock_allowed(identity, expected, seated, aligned, latched):
    return (
        identity == expected
        and bool(expected)
        and seated is True
        and aligned is True
        and latched is False
    )


def stations(task):
    if task == "cross":
        return [(-800, 600, 14), (0, 600, 14), (800, 600, 14)]
    if task == "rack":
        return [(0, 850, 150), (0, 850, 450)]
    if task == "side":
        return [(250, 560, 240), (0, 850, 240)]
    if task == "invert":
        return [(0, 620, 200)]
    if task == "change":
        return [(-170, 640, 165), (170, 640, 165)]
    return [
        dict(
            drawer=(0, 760, 260),
            door=(0, 760, 260),
            screw=(0, 650, 120),
            lid=(0, 640, 270),
        )[task]
    ]


def transfer(task, baseline):
    sites = stations(task)
    order = [0, 1, 2, 1, 0] if task == "cross" else [0, 1, 0]

    def approach(i):
        x, y, z = sites[i]
        if task == "cross":
            return [(x, y, 160 if baseline else 380), (x, y, z + 48), (x, y, z - 2)]
        outside = 710 if task == "rack" or i else 500
        front = y + (25 if baseline else -6)
        return [(x, outside, z + 40), (x, front, z + 40), (x, front, z)]

    for index, (a, b) in enumerate(zip(order, order[1:])):
        src, dst = approach(a), approach(b)
        if not index:
            yield Move("standby", src[0])
        for p in src[1:]:
            yield Move("approach", p)
        yield Move("grasp", src[-1], gap=CLOSE, event="grasp")
        for p in src[-2::-1]:
            yield Move("lift", p, gap=CLOSE)
        for i, p in enumerate(dst):
            if i == len(dst) - 1:
                p = (*p[:2], p[2] + 0.65)
            yield Move("deliver", p, gap=CLOSE)
        yield Move("open", p)
        for p in dst[-2::-1]:
            yield Move("withdraw", p)
        yield Move("verify", p, event="rest", target=sites[b])


def change():
    for i, (x, y, z) in enumerate(stations("change")):
        site = (x, y, z - 65)
        high = (x, y, z + 35)
        yield Move("over_rack", high)
        yield Move("dock", site, event="lock", target=(i,))
        yield Move("proof", high, event="follow", target=(i,))
        yield Move("use", (x, 510, z + 65), event="follow", target=(i,))
        yield Move("return", high)
        yield Move("park", site, event="unlock", target=(i,))
        yield Move("clear", high, event="parked", target=(i,))


def turn(task, angle):
    """Path of the tool tip about a public fixture axis."""
    a = radians(angle)
    x, y, z = stations(task)[0]
    if task == "drawer":
        return (x, y + 25 - angle, z)
    if task == "door":
        return (x - 210 + 210 * cos(a) + 25 * sin(a), y - 210 * sin(a) + 25 * cos(a), z)
    if task == "screw":
        return (x, y, z - 8 + angle / 60)
    if task == "lid":
        return (x, y + 70 - 45 * cos(a), z + 45 * sin(a))
    raise ValueError(task)


def operate(task, baseline):
    site = stations(task)[0]
    invert = task == "invert"
    tip = (0, 645 if baseline else 614, 200) if invert else turn(task, 0)
    above = (
        (tip[0], tip[1], tip[2] + 130)
        if task == "screw"
        else (tip[0], tip[1] - 110, tip[2])
    )
    yield Move("standby", above)
    yield Move("approach", tip)
    yield Move("grasp", tip, gap=CLOSE, event="grasp")
    if invert:
        pivot = (tip[0], tip[1], tip[2] + 145)
        yield Move("lift", pivot, gap=CLOSE)
        yield Move("turn", pivot, 180, CLOSE, "extent")
        yield Move("restore", pivot, 0, CLOSE)
        tip = (*tip[:2], tip[2] + 0.65)
        yield Move("lower", tip, gap=CLOSE)
    else:
        span = dict(drawer=130, door=60, screw=120, lid=100)[task]
        n = 1 if baseline else ceil(span / 4)
        for i in list(range(1, n + 1)) + list(range(n - 1, -1, -1)):
            value = span * i / n
            yield Move(
                "operate",
                turn(task, value),
                0 if task == "drawer" else value,
                CLOSE,
                "extent" if i == n else "closed" if i == 0 else "",
            )
    yield Move("release", tip)
    yield Move("withdraw", above, event="rest" if invert else "closed", target=site)


def plan(task, baseline=False):
    if task in ("cross", "side", "rack"):
        return list(transfer(task, baseline))
    if task == "change":
        return list(change())
    return list(operate(task, baseline))


def duration(a, b, baseline):
    travel = dist(a.tip, b.tip)
    return max(
        travel / (250 if baseline else 235),
        abs(a.angle - b.angle) / (70 if baseline else 45),
        abs(a.gap - b.gap) / 25,
    )
