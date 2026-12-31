"""T02-D. Square clearance permits a bounded, overlapping rectangular grid."""
# ruff: noqa: F821


def probes():
    yield 0.0, 0.0
    if MODE == "once":
        return
    for ring in (1, 2):
        for side in range(4):
            for i in range(-ring, ring):
                u, v = ((i, -ring), (ring, i), (-i, ring), (-ring, -i))[side]
                yield u * 0.0016, v * 0.0016


def move(x, y, z, steps):
    for _ in range(steps):
        s = yield Action(x, y, z)
    return s


def run(cue):
    yield from move(0.0, 0.0, 0.038, 29)
    for x, y in probes():
        if MODE == "once":
            yield from move(x, y, 0.038, 9)
        else:
            for _ in range(9):
                s = yield Action(x, y, 0.038)
                if max(abs(s.joints_m[0] - x), abs(s.joints_m[1] - y)) < 0.00009:
                    break
        s = yield from move(x, y, 0.031, 7)
        if s.joints_m[2] < 0.0325 and abs(s.forces_n[2]) < 2:
            s = yield from move(x, y, 0.010, 28)
            # A rim can guide a marginal probe inside while the side wall
            # remains loaded. Unload vertically and try the adjacent site.
            if MODE == "once" or max(map(abs, s.forces_n[:2])) < 0.001:
                yield from move(x, y, 0.052, 23)
                return
            yield from move(x, y, 0.038, 17)
        # Release rim load before commanding lateral motion.
        for _ in range(8):
            s = yield Action(x, y, 0.038)
            if MODE != "once" and s.joints_m[2] > 0.0375 and abs(s.forces_n[2]) < 1:
                break
        if s.joints_m[2] < 0.036 or abs(s.forces_n[2]) > 2:
            return
    yield from move(x, y, 0.052, 12)
