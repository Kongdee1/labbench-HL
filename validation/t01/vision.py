"""Deterministic image-plane perturbations. No policy, object poses or scores."""

import hashlib

import numpy as np
from PIL import Image


def sha(data):
    return hashlib.sha256(data).hexdigest()


def calibrate(rgb, index):
    """Fix an image-space window once, from the clean supply view only."""
    r, g, b = rgb[210:286, 178:294].astype(int).transpose(2, 0, 1)
    rows, cols = np.nonzero((g - r > 50) & (b - r > 50) & (g > 70))
    if not len(cols):
        raise ValueError("No teal supply pixels in calibration view")
    left, right = int(cols.min() + 178), int(cols.max() + 179)
    top, bottom = int(rows.min() + 210), int(rows.max() + 211)
    if not (10 <= right - left <= 48 and 15 <= bottom - top <= 56):
        raise ValueError("Unexpected calibration footprint")
    x = right + 20 if right + 20 <= 300 else left - 20
    return dict(
        bounds=[left, top, right, bottom],
        distractor_xy=[x, (top + bottom) // 2],
        side="left" if index % 2 == 0 else "right",
        clean_sha256=sha(rgb),
    )


def perturb(rgb, arm, view):
    if arm == "clean":
        return rgb
    if arm in ("contrast60", "contrast35"):
        gain = int(arm[-2:]) / 100
        lut = [round(128 + gain * (i - 128)) for i in range(256)]
        return np.asarray(Image.fromarray(rgb).point(lut * 3))
    changed = rgb.copy()
    if arm in ("occlude20", "occlude40"):
        left, top, right, bottom = view["bounds"]
        width = round((right - left) * int(arm[-2:]) / 100)
        start = left if view["side"] == "left" else right - width
        changed[top - 2 : bottom + 2, start : start + width] = (99, 99, 99)
    elif arm in ("teal18", "teal26"):
        x, y = view["distractor_xy"]
        half = int(arm[-2:]) // 2
        changed[y - half : y + half, x - half : x + half] = (10, 156, 171)
    else:
        raise ValueError("Unknown validation condition")
    return changed
