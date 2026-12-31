"""DH1 h1. Use the work order as a planar camera reference. Distances in m."""

_PARK = (0.0, -0.200, 0.070, 0.070)
_STEPS = []
_FOCAL = 0.5 * math.sqrt(640 * 640 + 360 * 360) / math.tan(39 * math.pi / 180)


def _xy(mask, height):
    # Camera faces down. Pixel rows increase toward negative table Y.
    rows, cols = np.nonzero(mask)
    scale = (0.600 - height) / _FOCAL
    return ((float(np.mean(cols)) - 319.5) * scale,
            (179.5 - float(np.mean(rows))) * scale)


def _plan(rgb):
    r = rgb[:, :, 0] * 1.0
    g = rgb[:, :, 1] * 1.0
    b = rgb[:, :, 2] * 1.0
    red = (r > 70) & (r > 1.7 * g) & (r > 1.6 * b)
    green = (g > 70) & (g > 1.7 * r) & (g > 1.6 * b)
    cyan = (b > 70) & (g > 0.55 * b) & (g < 1.3 * b) & (g > 1.7 * r) & (b > 1.7 * r)
    yellow = (r > 70) & (g > 0.55 * r) & (g < 1.3 * r) & (g > 1.7 * b) & (r > 1.7 * b)

    # The order and all three pads occupy disjoint parts of the image.
    u = np.arange(640)[None, :]
    v = np.arange(360)[:, None]
    order = (u < 145) & (v < 90)
    table = (u >= 145) & (u < 495) & (v > 80) & (v < 270)
    if np.sum(order & red) > 300:
        color = red
    elif np.sum(order & green) > 300:
        color = green
    else:
        return "uncertain"

    mark = table & color
    if np.sum(mark) < 70:
        return "uncertain"

    # Treat the work order as flush with the table and correct XY translation.
    ox, oy = _xy(order & color, 0.0)
    dx, dy = -0.300 - ox, 0.165 - oy
    mx, my = _xy(mark, 0.0042)
    tx, ty = mx + dx, my + dy - 0.032

    # Count yellow pixels locally so a second yellow tag cannot shift a centroid.
    near_x = abs((u - 319.5) * (0.5758 / _FOCAL) + dx - tx) < 0.030
    near_y = abs((179.5 - v) * (0.5758 / _FOCAL) + dy - ty) < 0.035
    if np.sum(yellow & near_x & near_y) > 70:
        return "occupied"
    tag = table & cyan
    if np.sum(tag) < 140:
        return "wrong"
    sx, sy = _xy(tag, 0.0242)
    sx, sy = sx + dx, sy + dy
    if abs(sx) > 0.225 or abs(sy) > 0.110 or abs(tx) > 0.205 or abs(ty) > 0.085:
        return "uncertain"

    # Keep the fingertips above the pad. Allow 2 mm spring travel per side
    # on an aligned box and settle at full lift before horizontal travel.
    opened = 0.054
    closed = 0.031
    pick = 0.0065
    carry = 0.042
    # Return to the pickup height before unloading the springs. On an
    # aligned box the intermediate gap still provides 0.8 mm per side
    # of preload. Open fully in one motion after both fingers unload.
    place = pick
    relaxed = 0.0334
    _STEPS.extend([
        ((sx, sy, 0.070, opened), 0.06),
        ((sx, sy, pick, opened), 0.08),
        ((sx, sy, pick, closed), 0.32),
        ((sx, sy, carry, closed), 0.20),
        ((tx, ty, carry, closed), 0.10),
        ((tx, ty, place, closed), 0.16),
        ((tx, ty, place, relaxed), 0.12),
        ((tx, ty, place, opened), 0.65),
        ((tx, ty, 0.070, opened), 0.04),
        (_PARK, 0.20),
    ])
    return "move"


def act(obs):
    if obs.time_s == 0:
        _STEPS.clear()
        status = _plan(obs.rgb)
        if status != "move":
            return Action(*_PARK), 0.0, status
    if not _STEPS:
        return Action(*_PARK), 0.0, "done"
    target, dwell = _STEPS.pop(0)
    return Action(*target), dwell, "move"
