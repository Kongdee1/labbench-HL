"""Open-loop motor phases with an RGB estimate of both pickup centres."""

from math import radians, tan

import numpy as np

from labbench.api import Action

PLANE_MM = 20
plan = []


def locate(mask):
    rows, cols = np.nonzero(mask)
    if not rows.size:
        return None
    # Back-project a bounding-box centre using the fixed overview calibration.
    focal = 240 / tan(radians(37 / 2))
    u = ((cols.min() + cols.max()) / 2 - 319.5) / focal
    v = (239.5 - (rows.min() + rows.max()) / 2) / focal
    depth = (0.84 - PLANE_MM / 1000) / (0.61 - 0.7924 * v)
    x, y = depth * u, -0.96 + depth * (0.7924 + 0.61 * v)
    if abs(x) <= 0.23 and abs(y) <= 0.16:
        return float(x), float(y)
    return None


def act(obs):
    tick = round(obs.time_s / 0.02)
    if tick < 15:
        return Action()
    if tick == 15:
        # Pick only from the supply half, excluding both coloured destinations.
        r, g, b = obs.rgb[:, :320].astype(float).transpose(2, 0, 1)
        orange = (r > 1.4 * g) & (r > 2 * b) & (r > 60)
        teal = (g > 1.6 * r) & (b > 1.6 * r) & (g > 50)
        for mask, goal_y in ((orange, -0.075), (teal, 0.075)):
            pickup = locate(mask)
            if pickup is None:
                continue
            destination = (0.17, goal_y)
            plan.extend(
                [
                    (100, Action(*pickup)),
                    (45, Action(*pickup, 0.008)),
                    (35, Action(*pickup, 0.008, 0.024)),
                    (40, Action(*pickup, 0.080, 0.024)),
                    (100, Action(*destination, 0.080, 0.024)),
                    (35, Action(*destination, 0.017, 0.024)),
                    (30, Action(*destination, 0.017, 0.060)),
                    (45, Action(*destination, 0.100, 0.060)),
                ]
            )
    tick -= 15
    for duration, target in plan:
        if tick < duration:
            return target
        tick -= duration
    return Action()
