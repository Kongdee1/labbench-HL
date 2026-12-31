"""Two independent volumetric standards and image-only granular metrology."""

import numpy as np
from metrology import Guard, measure, density, HEIGHT, WIDTH, LIMIT_UG
from panel import read
from zero import ZeroCheck

# Orthogonalised quadratic coordinates. The intercept is the mean fitted height.
X = np.linspace(-1, 1, WIDTH)
DESIGN = np.stack([np.ones(WIDTH), X, X * X - (X * X).mean()], axis=1)
PROJECTION = (DESIGN / (DESIGN**2).sum(axis=0)).T.copy()
MAX_DELTA = 0.5  # mg/mL


def standard_b(rgb, water):
    if not rgb or len(rgb) != 76 * 60 * 3:
        return None
    try:
        mass = read(rgb)
    except (StopIteration, IndexError):
        return None
    if type(mass) is not int:
        return None
    rho = mass / 7500
    return rho if abs(rho - (1000 if water else 800)) <= 40 else None


def centreline(y, power):
    """Fit a smooth surface between the upper and lower texture envelopes.

    Minimise sum |height - quadratic|**p with progressively larger even p.
    Newton steps use the previous solution as a warm start.
    """
    beta = PROJECTION @ y
    p = 4
    while p <= power:
        for _ in range(4):
            r = y - DESIGN @ beta
            scale = np.abs(r).max()
            if scale < 1e-6:
                return float(beta[0])
            w = (r / scale) ** (p - 2)
            matrix = DESIGN.T * w
            h = matrix @ DESIGN
            h.flat[::4] += 1e-7
            step = np.linalg.solve(h, matrix @ r) / (p - 1)
            beta += step
            if abs(step).max() < 0.002:
                break
        p *= 2
    return float(beta[0])


def profile(strip, band, rho, power):
    mass = measure(strip, band, rho)
    if mass is None or not mass or not power:
        return mass, False
    heights = np.count_nonzero(
        np.frombuffer(strip, np.uint8).reshape(HEIGHT, WIDTH) < 115, axis=0
    )
    # A smooth low-frequency trend alone does not justify envelope fitting.
    residual = heights - DESIGN @ (PROJECTION @ heights)
    if np.std(residual) < 2 or np.std(np.diff(residual)) >= np.std(residual) * 0.8:
        return mass, False
    centre, span = band
    h = centre - HEIGHT / 2 + centreline(heights, power)
    return (round(3000 * rho * h / span) if 0 <= h < span else None), True


class Dual(Guard):
    def __init__(self, goal, water, reserve, power):
        ZeroCheck.__init__(self, goal, water, reserve, camera=False)
        self.power = 0 if water else power
        self.rho = self.a = self.b = None
        self.readings = []
        self.fits = self.extra = 0

    def step(self, panel, band, strip, ref_a, ref_b):
        self.optical = self.gap = self.rho = None
        self.a = density(ref_a, self.water)
        self.b = standard_b(ref_b, self.water)
        if self.a is None or self.b is None:
            self.veto = "calibration"
            return "reject"
        if abs(self.a - self.b) > MAX_DELTA:
            self.veto = "disagree"
            return "reject"
        self.rho = (self.a + self.b) / 2
        seen = read(panel)
        if type(seen) is not int:
            return ZeroCheck.step(self, panel, None)
        mass, fit = profile(strip, band, self.rho, self.power)
        if mass is None or (self.samples < 2 and mass != 0):
            self.veto = "image"
            return "reject"
        self.fits += int(fit)
        if fit or self.readings:
            self.readings.append(mass)
            mass = round(sum(self.readings) / len(self.readings))
            if len(self.readings) < 3 and 1200 < abs(seen - mass) < 6000:
                self.optical, self.gap = mass, seen - mass
                self.extra += 1
                return 0
            self.readings.clear()
        if abs(seen - mass) > LIMIT_UG:
            self.veto = "conflict"
            action = "reject"
        else:
            action = ZeroCheck.step(self, panel, None)
        self.optical, self.gap = mass, seen - mass
        return action
