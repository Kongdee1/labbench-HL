"""Unload, settle and reprobe. Only joint and motor feedback are observable."""
# ruff: noqa: F821


def moves(a, n):
    for _ in range(n):
        s = yield a
    return s


def plan():
    yield 0.0, 0.0
    for ring in (1, 2):
        for side in range(4):
            for k in range(-ring, ring):
                i, j = ((k, -ring), (ring, k), (-k, ring), (-ring, -k))[side]
                yield i * 0.00152, j * 0.00152


def run(cue):
    yield from moves(Action(z=0.039), 29)
    for x, y in plan():
        yield from moves(Action(x, y, 0.039), 8)
        s = yield from moves(Action(x, y, 0.031), 10)
        if s.joints_m[2] < 0.032 and abs(s.forces_n[2]) < 1.5:
            for z in (0.027, 0.023, 0.019, 0.015, 0.011):
                s = yield from moves(Action(x, y, z), 7)
                if s.joints_m[2] - z > 0.0008 or abs(s.forces_n[2]) > 1.5:
                    break
            else:
                s = yield from moves(Action(x, y, 0.011), 14)
                if max(abs(s.forces_n[0]), abs(s.forces_n[1])) < 0.23:
                    yield from moves(Action(x, y, 0.052), 23)
                    return
        s = yield from moves(Action(x, y, 0.039), 17)
        if s.joints_m[2] < 0.037 or abs(s.forces_n[2]) > 1.5:
            break
    yield from moves(Action(x, y, 0.052), 15)
