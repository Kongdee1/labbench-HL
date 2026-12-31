"""Single-view contrast rule. Parameter search changes only BOX_PLANE."""

BOX_PLANE = 0.0242
steps = []


def pose(mask, z):
    v, u = np.nonzero(mask)
    if u.size < 45:
        raise ValueError
    scale = (0.6 - z) * 2 * math.tan(math.radians(39)) / math.hypot(640, 360)
    return (float(np.mean(u)) - 319.5) * scale, (179.5 - float(np.mean(v))) * scale


def locate(rgb):
    r, g, b = rgb.astype(float).transpose(2, 0, 1)
    # Compare chroma with the darkest channel. Ignore the task card for localization.
    a = (r > g + 45) & (r > b + 45)
    bmark = (g > r + 45) & (g > b + 45)
    roi = np.arange(640)[None, :] > 150
    dest = a if a[:95, :150].sum() > bmark[:95, :150].sum() else bmark
    x, y = pose(dest & roi, 0.0042)
    y -= 0.032
    other = (r > b + 45) & (g > b + 45) & roi
    if other.sum() >= 45:
        ox, oy = pose(other, 0.0242)
        if math.hypot(ox - x, oy - y) < 0.035:
            return "occupied"
        if ((g > r + 45) & (b > r + 45) & roi).sum() < 45:
            return "wrong"
    sx, sy = pose((g > r + 45) & (b > r + 45) & roi, BOX_PLANE)
    steps.extend(
        [
            (sx, sy, 0.070, 0.060, 0.12),
            (sx, sy, 0.009, 0.060, 0.12),
            (sx, sy, 0.009, 0.031, 0.24),
            (sx, sy, 0.050, 0.031, 0.12),
            (x, y, 0.050, 0.031, 0.12),
            (x, y, 0.009, 0.031, 0.12),
            (x, y, 0.009, 0.060, 0.55),
            (x, y, 0.070, 0.060, 0.12),
            (0, -0.200, 0.070, 0.070, 0.15),
        ]
    )
    return "move"


def act(obs):
    if obs.time_s == 0:
        steps.clear()
        try:
            verdict = locate(obs.rgb)
        except ValueError:
            verdict = "uncertain"
        if verdict != "move":
            return Action(), 0.0, verdict
    if not steps:
        return Action(), 0.0, "done"
    x, y, z, gap, wait = steps.pop(0)
    return Action(x, y, z, gap), wait, "move"
