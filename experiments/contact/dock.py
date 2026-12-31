"""T02-D. Square clearance permits a bounded, overlapping rectangular grid."""
# ruff: noqa: F821


def probes():
    yield 0.0, 0.0
    if MODE == "once":
        return
    for ring in (1, 2):
        for i in range(-ring, ring):
            for u, v in ((i, -ring), (ring, i), (-i, ring), (-ring, -i)):
                yield u * 0.0016, v * 0.0016


def move(x, y, z, steps):
    for _ in range(steps):
        s = yield Action(x, y, z)
    return s


def run(cue):
    yield from move(0.0, 0.0, 0.038, 29)
    for x, y in probes():
        yield from move(x, y, 0.038, 9)
        s = yield from move(x, y, 0.031, 7)
        if s.joints_m[2] < 0.0325 and abs(s.forces_n[2]) < 2:
            yield from move(x, y, 0.010, 28)
            yield from move(x, y, 0.052, 23)
            return
        # Release rim load before commanding lateral motion.
        s = yield from move(x, y, 0.038, 8)
        if s.joints_m[2] < 0.036 or abs(s.forces_n[2]) > 2:
            return
    yield from move(x, y, 0.052, 12)
