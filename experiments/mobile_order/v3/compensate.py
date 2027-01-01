"""Sensor-only arithmetic in a dedicated worker. The scale and receiving ledger stay outside."""

import json
from math import isfinite
from statistics import median
import sys


def correction(slope, response, relaxation, tuning):
    width, gain, bias = tuning
    if not (
        isfinite(slope)
        and slope > 0
        and 0.2 <= response <= 0.9
        and len(relaxation) >= 3
        and all(0.05 <= r <= 1 for r in relaxation)
        and max(relaxation) - min(relaxation) < 0.08
    ):
        raise ValueError("invalid channel")
    strength = median(relaxation) / 0.35
    nearest = round(strength)
    if nearest > 0 and abs(nearest - strength) <= width:
        strength = nearest
    # Convert the correction in digital volume units back through this tool's approved slope.
    amplitude = max(0.08, response - 0.2)
    return min(2.2, max(0.8, strength * (gain + bias / amplitude) / slope))


if __name__ == "__main__":
    for line in sys.stdin:
        print(json.dumps(correction(*json.loads(line)), allow_nan=False), flush=True)
