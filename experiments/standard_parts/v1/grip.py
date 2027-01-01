"""Reacquire at home before reaching. Never authorize a blind lift."""
# ruff: noqa: F821


def locate(frame):
    if frame is None:
        return None
    r, g, b = frame.astype(np.int16).transpose(2, 0, 1)
    y, x = np.nonzero((r > 95) & (r > g + 32) & (g > b + 26))
    if len(y) < 300:
        return None
    scale = 2 * 0.238 * math.tan(math.radians(47) / 2) / 480
    return -0.130 + (float(x.mean()) - 319.5) * scale, -0.075 - (
        float(y.mean()) - 239.5
    ) * scale


def hold(a, n):
    for _ in range(n):
        state = yield a
    return state


def run(cue):
    target = locate((yield "rgb"))
    if target is None:
        yield from hold(Action(), 20)
        target = locate((yield "rgb"))
    if target is None:
        return
    x, y = target
    # Cross the supply half above the tallest part, then descend in place.
    s = yield from hold(Action(x, y, 0.065), 100)
    if max(abs(s.joints_m[0] - x), abs(s.joints_m[1] - y)) > 0.001:
        return
    bottom = 0.016
    s = yield from hold(Action(x, y, bottom), 145)
    if abs(s.joints_m[2] - bottom) > 0.001:
        return
    s = yield from hold(Action(x, y, bottom, 0.020), 55)
    if not 0.026 < sum(s.joints_m[3:]) < 0.043:
        yield from hold(Action(x, y, bottom), 55)
        return
    yield from hold(Action(x, y, bottom + 0.059, 0.020), 178)
