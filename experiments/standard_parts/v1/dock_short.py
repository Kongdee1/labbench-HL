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


def readings(a, n):
    data = []
    for _ in range(n):
        data.append((yield a))
    return data


def mean(seq, axis):
    return sum(s.forces_n[axis] for s in seq) / len(seq)


def run(cue):
    rest = (yield from readings(Action(z=0.0378), 225))[-42:]
    if abs(rest[-1].joints_m[2] - 0.0378) > 0.001 or abs(rest[-1].forces_n[2]) > 1.5:
        return
    zero = [mean(rest, i) for i in (0, 1)]
    # Compare the difference of two means against its estimated uncertainty.
    variance = sum((s.forces_n[i] - zero[i]) ** 2 for s in rest for i in (0, 1)) / (
        2 * (len(rest) - 1)
    )
    threshold = max(0.001, 2.45 * math.sqrt(variance * (1 / len(rest) + 1 / 8)))
    planned = iter(plan())
    fix = None
    for _ in range(25):
        x, y = fix or next(planned)
        fix = None
        yield from moves(Action(x, y, 0.0378), 9)
        z = 0.031
        samples = yield from readings(Action(x, y, z), 29)
        if samples[-1].joints_m[2] < 0.032 and abs(samples[-1].forces_n[2]) < 1.5:
            for z in (0.027, 0.023, 0.019, 0.015, 0.011):
                samples = yield from readings(Action(x, y, z), 20)
                s = samples[-1]
                if s.joints_m[2] - z > 0.0008 or abs(s.forces_n[2]) > 1.5:
                    break
            else:
                samples = yield from readings(Action(x, y, z), 33)

        s = samples[-1]
        side = [mean(samples[-8:], i) - zero[i] for i in (0, 1)]
        lateral = max(map(abs, side))
        if z == 0.011 and s.joints_m[2] < 0.012 and lateral < threshold:
            yield from moves(Action(x, y, 0.052), 126)
            return

        # Under compression the motor pulls toward the requested location.
        # Reverse that effort only after lifting clear of the face.
        if lateral > (0.14 if z == 0.031 else 0.001) and (
            z < 0.031 or s.joints_m[2] < 0.0337
        ):

            def relief(f, k):
                if abs(f) < max(0.24 * lateral, 0.75 * threshold):
                    return 0.0
                return math.copysign(min(0.00135, abs(f) / k + 0.00043), f)

            fix = x - relief(side[0], 2400), y - relief(side[1], 2600)
        s = yield from moves(
            Action(x, y, 0.0378), math.ceil((0.0378 - z) / 0.00036) + 10
        )
        if s.joints_m[2] < 0.037 or abs(s.forces_n[2]) > 1.5:
            break
    yield from moves(Action(x, y, 0.052), 50)
