"""P4.1 rejects inconsistent final confirmations and guards against extreme texture."""

import numpy as np
from dual import Dual, DESIGN, PROJECTION, standard_b, MAX_DELTA, centreline
from metrology import measure, density, WIDTH, HEIGHT, LIMIT_UG
from zero import ZeroCheck
from panel import read


def primary(panel):
    """Decode the primary instrument alone with the frozen P1 digit reader."""
    green = panel[1::3]
    start = next(i for i, v in enumerate(green) if v > 120)
    frame = bytearray(panel)
    first = (start // 76 + 5) * 76 * 3
    n = 13 * 76 * 3
    for offset in (16 * 76 * 3, 32 * 76 * 3):
        frame[first + offset : first + offset + n] = panel[first : first + n]
    return read(frame)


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
    z = residual / np.std(residual)
    # Extreme single ridges pull a high-power fit off centre. Retain the
    # correlated flag so independent repeat measurements are still requested.
    if np.max(np.abs(z)) > 2.35 or np.mean((z * z) ** 2) > 2.4:
        return mass, True
    centre, span = band
    h = centre - HEIGHT / 2 + centreline(heights, power)
    return (round(3000 * rho * h / span) if 0 <= h < span else None), True


class Adaptive(Dual):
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
        if action == "accept":
            confirmed = primary(panel)
            if (
                type(confirmed) is not int
                or abs(confirmed - self.goal) > self.goal // 500
            ):
                self.veto = "primary"
                action = "reject"
        self.optical, self.gap = mass, seen - mass
        return action
