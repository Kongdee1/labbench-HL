"""Open-loop motor phases with an RGB estimate of both pickup centres."""

from math import radians, tan

import numpy as np

from labbench.api import Action

TEAL_MM = 26
INNER_PCT = 55
GAP_PX = 10
plan = []


def column_edges(pixels):
    edges = {}
    for y, x in pixels:
        low, high = edges.get(x, (y, y))
        edges[x] = min(low, y), max(high, y)
    return edges


def stripe_votes(first, second, white):
    # A bounding rectangle can overlap even when local spans are disjoint.
    above = below = 0
    for x in first.keys() & second.keys():
        top, bottom = first[x]
        other_top, other_bottom = second[x]
        start, stop = min(bottom, other_bottom) + 1, max(top, other_top)
        gap = stop - start
        if 1 <= gap <= GAP_PX and 2 * white[start:stop, x].sum() >= gap:
            if bottom < other_top:
                above += 1
            else:
                below += 1
    return max(above, below)


def internal_votes(edges, mask, white):
    """Count columns with a white gap between two teal runs of this component."""
    votes = 0
    for x, (top, bottom) in edges.items():
        rows = np.flatnonzero(mask[top : bottom + 1, x]) + top
        for i in np.flatnonzero(np.diff(rows) > 1):
            start, stop = rows[i] + 1, rows[i + 1]
            gap = stop - start
            # Require teal support on both sides, not an isolated edge pixel.
            if start - top < 2 or bottom - stop < 1 or gap > GAP_PX:
                continue
            if (
                mask[start - 2, x]
                and mask[stop + 1, x]
                and 2 * white[start:stop, x].sum() >= gap
            ):
                votes += 1
                break
    return votes


def teal_region(mask, white):
    """Find the block on the supply side, optionally bridging a white stripe."""
    height, width = mask.shape
    remaining = set(zip(*np.nonzero(mask)))
    regions = {}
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
            regions[(len(pixels), top, left, bottom, right)] = column_edges(pixels)
    # Reject thin trim even if its area is large.
    cores = [r for r in regions if 0.5 <= (r[3] - r[1] + 1) / (r[4] - r[2] + 1) <= 2.5]
    if not cores:
        return None
    # Score every plausible striped object BEFORE choosing by area.
    matches = []
    for core in cores:
        _, top, left, bottom, right = core
        for region, edges in regions.items():
            if region == core:
                continue
            _, t, x0, b, x1 = region
            overlap = min(right, x1) - max(left, x0) + 1
            span = max(right - left, x1 - x0) + 1
            if overlap < 0.65 * span or max(bottom, b) - min(top, t) + 1 > 56:
                continue
            votes = stripe_votes(regions[core], edges, white)
            if 100 * votes >= 55 * overlap:
                box = min(top, t), min(left, x0), max(bottom, b), max(right, x1)
                matches.append((votes, region, box))
    if matches:
        return max(matches)[-1]
    # Leave every successful two-region detection unchanged. An edge bridge
    # may connect the two sides of a slanted stripe into one component.
    for core in cores:
        votes = internal_votes(regions[core], mask, white)
        if 100 * votes >= INNER_PCT * (core[4] - core[2] + 1):
            matches.append((votes, core, core[1:]))
    return max(matches)[-1] if matches else None


def masks(supply):
    rgb = supply.astype(float)
    black, peak = rgb.min(), rgb.max()
    if peak - black < 16:
        return None
    rgb = (rgb - black) * (255 / (peak - black))
    r, g, b = rgb.transpose(2, 0, 1)
    orange = (r > 1.4 * g) & (r > 2 * b) & (r > 60)
    teal = (g > 1.6 * r) & (b > 1.6 * r) & (g > 50)
    low = rgb.min(axis=2)
    white = (low > 110) & (rgb.max(axis=2) - low < 55)
    return orange, teal, white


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
        colors = masks(obs.rgb[:, :320])
        if colors is None:
            return Action()
        orange, teal, white = colors
        rows, cols = np.nonzero(orange)
        bottle = (rows.min(), cols.min(), rows.max(), cols.max()) if rows.size else None
        for bounds, plane, goal_y in (
            (bottle, 20, -0.075),
            (teal_region(teal, white), TEAL_MM, 0.075),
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
