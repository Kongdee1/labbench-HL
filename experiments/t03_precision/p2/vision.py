"""Estimate mass in micrograms from two ruler ticks and a side silhouette."""

import numpy as np


def estimate(rgb, water):
    pic = np.frombuffer(rgb, np.uint8).reshape(240, 96, 3)
    r, g, b = pic[:, :22].transpose(2, 0, 1)
    rows, cols = np.where((r > 135) & (g < 65) & (b > 65))
    if len(rows) != 42:
        return None
    zero, span = rows[-1] - 1, rows[-1] - rows[0] - 2
    if span < 180:
        return None
    left = cols.min() + 10
    roi = pic[zero - span : zero, left : left + 56]
    channel = roi[:, :, 2].astype(np.int16) - roi[:, :, 0]
    occupied = (channel > 75) if water else (channel < -75)
    heights = occupied.sum(axis=0)
    if np.ptp(heights) > 14 or heights.max() >= span:
        return None
    # Reject obscured windows and disconnected silhouettes.
    if roi.max(axis=2).min() < 100 or np.any(occupied[:-1] & ~occupied[1:]):
        return None
    return round(float(heights.mean()) / span * (3000000 if water else 2400000))
