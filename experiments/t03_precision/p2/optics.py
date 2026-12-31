"""Synthetic side camera of a cylindrical receiver. This is the environment.
Photometry and volume calibration are independent of all three load cells.
"""

import numpy as np
from random import Random

# A 3 mL calibrated span, cylindrical bore. Pixels sample through the centre.
W, H = 96, 240
WIDTH = 56
RULER_ML = 3.0
X = np.linspace(-1, 1, WIDTH)


class Camera:
    def __init__(self, seed, water, disturbance=""):
        rng = Random(seed + 0xD000)
        self.x = rng.randint(13, 23)
        self.bottom = rng.randint(219, 233)
        self.span = rng.randint(192, 210)
        self.water = water
        self.disturbance = disturbance
        # True density is not supplied to the estimator. Packing varies more
        # than the water density. Units are mg / mL, and area is in mm².
        self.density = rng.uniform(998, 1002) if water else rng.uniform(790, 810)
        self.area = rng.uniform(98, 102)
        self.px_per_mm = self.span / (RULER_ML * 1000 / self.area)
        self.tilt = rng.uniform(-0.55, 0.55)
        self.light = rng.uniform(0.74, 1.0)
        x, b, h = self.x, self.bottom, self.span
        bg = np.full((H, W, 3), (228, 231, 235), dtype=np.uint8)
        bg[b - h - 3 : b + 3, x - 2 : x + WIDTH + 2] = (100, 115, 127)
        bg[b - h - 3 : b, x : x + WIDTH] = (242, 244, 245)
        for j in range(31):
            y = b - round(h * j / 30)
            bg[y : y + 1, x + WIDTH + 3 : x + WIDTH + (13 if j % 5 == 0 else 8)] = (
                64,
                78,
                95,
            )
        # External fiducials at the zero and full scale graduations.
        for y in (b, b - h):
            bg[y - 1 : y + 2, x - 10 : x - 3] = (208, 39, 102)
        bg[b - h - 4 : b - h - 2, x - 5 : x + WIDTH + 5] = (94, 109, 117)
        if disturbance == "scale":
            self.px_per_mm *= 1.12
        self.base = (bg * self.light).astype(np.uint8)
        color = (44, 154, 217) if water else (189, 120, 39)
        self.fill = (np.array(color) * self.light).astype(np.uint8)
        self.seed = seed

    def render(self, inside_ug, k):
        frame = self.base.copy()
        if inside_ug:
            volume_mm3 = inside_ug / self.density
            height = volume_mm3 / self.area * self.px_per_mm
            # The coating curves up near the walls. A granular pile is uneven.
            rng = Random(self.seed + 0xE000 + k)
            rough = 0.32 if self.water else 1.35
            slope = self.tilt + rng.uniform(-rough, rough)
            curve = (0.42 if self.water else -2.1) * (X**2 - 1 / 3)
            texture = (
                np.array(rng.choices((-0.9, -0.45, 0, 0.45, 0.9), k=WIDTH)) * rough
            )
            contour = height + slope * X + curve + texture
            top = self.bottom - np.rint(contour).astype(int).clip(0, self.span)
            left, right = top.min(), top.max()
            region = frame[:, self.x : self.x + WIDTH]
            region[right : self.bottom] = self.fill
            region[left:right][np.arange(left, right)[:, None] >= top] = self.fill
            if self.disturbance == "occluded":
                frame[35:222, 5:90] = (55, 59, 68)
        return frame.tobytes()
