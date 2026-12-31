"""P3 optical interlock. The only measurement inputs are camera pixels."""

import numpy as np
from zero import ZeroCheck
from panel import read
from vision import estimate

WIDTH, HEIGHT, ZOOM = 896, 224, 16
LIMIT_UG = 2500


def density(reference, water):
    """Return mg/mL from the median mass of a separate 5 mL standard."""
    if not reference or len(reference) != 76 * 60 * 3:
        return None
    try:
        mass = read(reference)
    except (StopIteration, IndexError):
        return None
    if type(mass) is not int:
        return None
    rho = mass / 5000
    if abs(rho - (1000 if water else 800)) > 40:
        return None
    return rho


def window(rgb, water):
    """Locate the capture band using the coarse image alone (rows above zero)."""
    if not rgb or len(rgb) != 96 * 240 * 3:
        return None
    coarse = estimate(rgb, water)
    if coarse is None:
        return None
    img = np.frombuffer(rgb, np.uint8).reshape(240, 96, 3)
    r, g, b = img[:, :22].transpose(2, 0, 1)
    ticks = np.flatnonzero(np.any((r > 135) & (g < 65) & (b > 65), axis=1))
    if len(ticks) != 6 or not np.array_equal(np.diff(ticks)[[0, 1, 3, 4]], [1] * 4):
        return None
    span = int(ticks[-1] - ticks[0] - 2) * ZOOM
    centre = round(coarse * span / (3000000 if water else 2400000))
    return centre, span


def measure(strip, band, rho):
    """Infer the visible boundary from backlit monochrome samples."""
    if band is None or not strip or len(strip) != WIDTH * HEIGHT or rho is None:
        return None
    pixels = np.frombuffer(strip, np.uint8).reshape(HEIGHT, WIDTH)
    # A clear strip must have bright headspace and a dark lower edge in every column.
    if pixels.min() < 20 or pixels[0].min() < 140 or pixels[-1].max() > 95:
        return None
    dark = pixels < 115
    if np.any(dark[:-1] & ~dark[1:]):
        return None
    centre, span = band
    h = centre - HEIGHT / 2 + np.count_nonzero(dark) / WIDTH
    if not 0 <= h < span:
        return None
    return round(3000 * rho * h / span)


class Guard(ZeroCheck):
    def __init__(self, goal, water, reserve, reference, *, calibrated=True):
        super().__init__(goal, water, reserve, camera=False)
        self.rho = density(reference, water) if calibrated else (1000 if water else 800)

    def step(self, panel, band, strip):
        self.optical = self.gap = None
        if self.rho is None:
            self.veto = "calibration"
            return "reject"
        value = read(panel)
        if type(value) is not int:
            return super().step(panel, None)
        mass = measure(strip, band, self.rho)
        if mass is None or (self.samples < 2 and mass != 0):
            self.veto = "image"
            return "reject"
        gap = value - mass
        if abs(gap) > LIMIT_UG:
            self.veto = "conflict"
            action = "reject"
        else:
            action = super().step(panel, None)
        self.optical, self.gap = mass, gap
        return action
