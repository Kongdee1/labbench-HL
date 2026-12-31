"""P3 environment adapter for a coaxial band camera and a separate calibrator."""

from random import Random
import numpy as np
from optics import Camera
from plant import display

X = np.linspace(-1, 1, 896)
ROWS = np.arange(224)[:, None]


class Head(Camera):
    def __init__(self, scene, condition):
        super().__init__(scene.seed, scene.water, condition)
        self.rng_seed = scene.seed + 0xB000
        self.bright = round(235 * self.light)
        self.dark = round(65 * self.light)

    def reference(self):
        if self.disturbance == "missing":
            return None
        rng = Random(self.rng_seed)
        ml = 5 + rng.uniform(-0.0005, 0.0005)
        ug = ml * self.density * 1000 + rng.uniform(-300, 300)
        if self.disturbance in ("miscal", "combined"):
            ug *= 1.003
        values = [100 * round((ug + rng.uniform(-200, 200)) / 100) for _ in range(3)]
        return display(values, True, True, self.pose_for_reference(rng)).tobytes()

    @staticmethod
    def pose_for_reference(rng):
        return rng.randint(2, 12), rng.randint(1, 8), rng.randint(165, 255)

    def capture(self, inside_ug, k, centre):
        # Fixed lower mask at the cup floor. Row indices increase downwards.
        if not inside_ug:
            return bytes([self.bright]) * (112 * 896) + bytes([self.dark]) * (112 * 896)
        height = inside_ug / self.density / self.area * self.px_per_mm
        rng = Random(self.seed + 0xE000 + k)
        rough = 0.32 if self.water else 1.35
        slope = self.tilt + rng.uniform(-rough, rough)
        curve = (0.42 if self.water else -2.1) * (X**2 - 1 / 3)
        # Retain the original 56 texture samples. Interleaved sites are independent
        # in the primary model. Separate stress tests use correlated blocks.
        levels = (-0.9, -0.45, 0, 0.45, 0.9)
        original = np.array(rng.choices(levels, k=56))
        if self.disturbance.startswith("correlated"):
            texture = np.repeat(original, 16)
        else:
            fine = np.random.default_rng(self.rng_seed + k)
            texture = (fine.integers(0, 5, size=896) - 2) * 0.45
            texture[::16] = original
        h = 16 * (height + slope * X + curve + rough * texture)
        edge = 112 + centre - np.rint(h).astype(int).clip(0, self.span * 16)
        image = np.empty((224, 896), dtype=np.uint8)
        a, b = np.clip([edge.min(), edge.max()], 0, 224)
        image[:a] = self.bright
        image[b:] = self.dark
        image[a:b] = np.where(ROWS[a:b] >= edge, self.dark, self.bright)
        if self.disturbance == "blocked":
            image[:, 180:320] = 0
        return image.tobytes()
