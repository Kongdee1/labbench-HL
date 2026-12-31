"""One registered approach. Coordinates in metres. No retry on unexpected load."""
# ruff: noqa: F821


def run(cue):
    if not all(math.isfinite(v) and abs(v) <= 0.0041 for v in cue):
        return
    x, y = cue
    for _ in range(225):
        state = yield Action(z=0.036)
    if abs(state.joints_m[2] - 0.036) > 0.001 or abs(state.forces_n[2]) > 1.5:
        return
    for _ in range(12):
        yield Action(x, y, 0.036)
    for z in (0.032, 0.028, 0.023, 0.019, 0.015, 0.011):
        for _ in range(21):
            state = yield Action(x, y, z)
            if abs(state.forces_n[2]) >= 12:
                break
        if abs(state.forces_n[2]) > 1.5 or abs(state.joints_m[2] - z) > 0.0008:
            break
    else:
        for _ in range(33):
            state = yield Action(x, y, 0.011)
            if abs(state.forces_n[2]) > 1.5:
                break
    for _ in range(126):
        yield Action(x, y, 0.052)
