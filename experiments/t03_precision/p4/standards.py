"""Environment-only references and optical stress cases. Original scenes use P3 Head."""

from random import Random
import numpy as np
from microscope import Head
from plant import display


class Station:
    def __init__(self, s, g):
        self.group = g
        self.head = Head(
            s, "correlated_beads" if g in ("static", "skew", "corr5", "corr10") else g
        )
        self.a = self.head.reference()
        if g == "common":
            self.a = Head(s, "combined").reference()
        self.running_a = Head(s, "combined").reference() if g == "online" else self.a
        # B is a separate calibrated vessel on a different reference balance.
        rng = Random(s.seed + 0x4B00)
        volume = 7.5 + rng.uniform(-0.0006, 0.0006)
        ug = volume * self.head.density * 1000 + rng.uniform(-350, 350)
        if g in ("common", "bad_b"):
            ug *= 1.003
        digits = [round((ug + rng.uniform(-200, 200)) / 100) * 100 for _ in range(3)]
        self.b = (
            None
            if g == "lost_b"
            else display(digits, True, True, Head.pose_for_reference(rng)).tobytes()
        )
        self.cache = {}

    def snapshot(self, truth, k):
        key = truth, k
        if key not in self.cache:
            from metrology import window

            head = self.head
            j = 0 if self.group == "static" else k
            side = head.render(truth, j)
            band = window(side, head.water)
            strip = head.capture(truth, j, band[0]) if band else None
            if self.group == "skew" and truth and strip:
                # Raised ridges on one quarter of the visible surface.
                pixels = np.frombuffer(strip, np.uint8).reshape(224, 896).copy()
                pixels[:-14, :224] = pixels[14:, :224].copy()
                strip = pixels.tobytes()
            self.cache[key] = side, band, strip
        return self.cache[key]
