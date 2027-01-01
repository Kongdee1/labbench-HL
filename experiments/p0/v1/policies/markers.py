"""Reject ambiguous registration. Use the centre of the closest consistent pair in mm."""

from math import dist, isfinite


def register(readings):
    if len(readings) != 3 or any(
        len(p) != 2 or not all(map(isfinite, p)) for p in readings
    ):
        return None
    error, a, b = min(
        (dist(p, q), p, q) for i, p in enumerate(readings) for q in readings[:i]
    )
    if error > 0.18:
        return None
    return tuple((u + v) / 2 for u, v in zip(a, b))
