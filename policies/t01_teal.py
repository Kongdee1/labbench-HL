"""Open-loop motor phases with an RGB estimate of both pickup centres."""

from math import radians, tan

import numpy as np

from labbench.api import Action

TEAL_MM = 20
GAP_PX = 10
plan = []


def teal_region(mask):
    """Find the block on the supply side, optionally bridging a white stripe."""
    height, width = mask.shape
    remaining = set(zip(*np.nonzero(mask)))
    regions = []
    # Walk only foreground pixels, using eight-neighbour connectivity.
    while remaining:
        pixels = [remaining.pop()]
        for row, col in pixels:
            for y in range(row - 1, row + 2):
                for x in range(col - 1, col + 2):
                    if (y, x) in remaining:
                        remaining.remove((y, x))
                        pixels.append((y, x))
        if len(pixels) < 32:
            continue
        top, left = np.min(pixels, axis=0)
        bottom, right = np.max(pixels, axis=0)
        if top == 0 or left == 0 or bottom == height - 1 or right == width - 1:
            continue
        w, h = right - left + 1, bottom - top + 1
        if 10 <= w <= 48 and 4 <= h <= 56 and len(pixels) >= 0.35 * w * h:
            regions.append((len(pixels), top, left, bottom, right))
    # Largest compact core first. Reject thin trim even if its area is large.
    cores = [r for r in regions if 0.5 <= (r[3] - r[1] + 1) / (r[4] - r[2] + 1) <= 2.5]
    if not cores:
        return None
    core = max(cores)
    _, top, left, bottom, right = core
    if GAP_PX:
        matches = []
        for region in regions:
            _, other_top, other_left, other_bottom, other_right = region
            gap = max(other_top - bottom, top - other_bottom) - 1
            overlap = min(right, other_right) - max(left, other_left) + 1
            span = max(right - left, other_right - other_left) + 1
            if (
                0 <= gap <= GAP_PX
                and overlap >= 0.65 * span
                and max(bottom, other_bottom) - min(top, other_top) + 1 <= 56
            ):
                matches.append((gap, -overlap, region))
        if matches:
            _, _, (_, other_top, other_left, other_bottom, other_right) = min(matches)
            top, left = min(top, other_top), min(left, other_left)
            bottom, right = max(bottom, other_bottom), max(right, other_right)
    return top, left, bottom, right


def locate(bounds, plane_mm):
    top, left, bottom, right = bounds
    # Back-project a bounding-box centre using the fixed overview calibration.
    focal = 240 / tan(radians(37 / 2))
    u = ((left + right) / 2 - 319.5) / focal
    v = (239.5 - (top + bottom) / 2) / focal
    depth = (0.84 - plane_mm / 1000) / (0.61 - 0.7924 * v)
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
        rows, cols = np.nonzero(orange)
        bottle = (rows.min(), cols.min(), rows.max(), cols.max()) if rows.size else None
        for bounds, plane, goal_y in (
            (bottle, 20, -0.075),
            (teal_region(teal), TEAL_MM, 0.075),
        ):
            if bounds is None:
                continue
            pickup = locate(bounds, plane)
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
