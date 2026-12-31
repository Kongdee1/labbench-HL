"""T01-G. Mode and public API names are injected by the restricted worker."""
# ruff: noqa: F821


def locate(frame):
    if frame is None:
        return None
    r, g, b = frame.astype(np.int16).transpose(2, 0, 1)
    row, col = np.nonzero((r > 130) & (r > g + 38) & (g > b + 35))
    if len(row) < 300:
        return None
    # Calibrated top view. Halfway between centre and upper face for the
    # projected outline of a cylinder, with the top face dominant.
    scale = 2 * (0.280 - 0.042) * math.tan(math.radians(47) / 2) / 480
    return -0.130 + (col.mean() - 319.5) * scale, -0.075 - (row.mean() - 239.5) * scale


def move(x, y, z, gap, steps):
    for _ in range(steps):
        obs = yield Action(x, y, z, gap)
    return obs


def run(cue):
    target = cue
    tries = 2 if MODE in ("gap", "retry") else 1
    for attempt in range(tries):
        if MODE != "once":
            estimate = locate((yield "rgb"))
            if estimate is not None:
                target = estimate
        x, y = target
        yield from move(x, y, 0.100, 0.070, 57)
        yield from move(x, y, 0.006, 0.070, 44)
        peak_y = 0.0
        for _ in range(34):
            s = yield Action(x, y, 0.006, 0.020)
            peak_y = max(peak_y, abs(s.forces_n[1]))
        risky = MODE == "retry" and peak_y > 0.045
        if (sum(s.joints_m[3:]) > 0.023 and not risky) or MODE == "once":
            yield from move(x, y, 0.065, 0.020, 43)
            return
        if attempt + 1 == tries:
            return
        # Empty or off-centre closure. Open before withdrawing to reobserve from home.
        yield from move(x, y, 0.006, 0.070, 33)
        yield from move(x, y, 0.100, 0.070, 44)
        yield from move(0.0, 0.0, 0.100, 0.070, 57)
