"""Reading rules for the lab cup: calibrated pH, robust settling and a mass balance.

Dosed mass comes from the sealed base bottle, because the open cup evaporates.
The cup scale is the independent witness: loss proportional to time is
evaporation, loss proportional to dose is a leak or a wrong scale.
"""
import math
from statistics import mean, median, stdev

from .baseline import Stop
from .careful import response_time

EVAPORATION_MAX = 2.5e-4  # g/s
LEAK_LIMIT, RESIDUAL_LIMIT = 0.01, 0.004


def probe_check(cup):
    """Response time, slope and zero error from one pH 4 to 7 buffer step."""
    for seconds in (40, 120):
        trace = cup.step_test(seconds=seconds)
        flat = abs(mean(p for _, p in trace[-5:]) - mean(p for _, p in trace[-10:-5])) <= 0.02
        if flat or seconds == 120:
            break
    tau = response_time(trace)
    span = (mean(p for _, p in trace[-5:]) - trace[0][1]) / (1 - math.exp(-(seconds - 2) / tau))
    return tau, span / 3.0, trace[0][1] + span - 7.0


class Bench:
    """Wraps one cup: settle, stop the stirrer, weigh, correct and check."""

    def __init__(self, cup, window_s, slope, offset, *, coarse=0.03, fine=0.01, windows=15, fine_from=8.0):
        self.fine_from = fine_from
        self.cup, self.window_s, self.slope, self.offset = cup, window_s, slope, offset
        self.coarse, self.fine, self.windows = coarse, fine, windows
        self.log = []

    def _ph(self):
        seen = []
        for _ in range(15):
            ph = self.cup.observe()["ph"]
            if ph is not None:
                seen.append(ph)
            if len(seen) == 5:
                break
        else:
            raise Stop("readings_missing")
        return 7 + (median(seen) - self.offset - 7) / self.slope

    def __call__(self, _=None):
        last = self._ph()
        for _ in range(self.windows):
            self.cup.wait(self.window_s)
            now = self._ph()
            limit = self.fine if self.fine_from <= now <= 11.0 else self.coarse
            if abs(now - last) <= limit:
                break
            last = now
        else:
            raise Stop("unstable_ph")
        mass, t = self.cup.weigh(), self.cup.observe()["time_s"]
        loss, gain = mass["bottle_loss_g"], mass["cup_gain_g"]
        self.log.append((t, loss, gain))
        if not -0.01 - 0.004 * loss <= loss - gain <= 0.01 + 0.004 * loss + EVAPORATION_MAX * t:
            raise Stop("mass_mismatch")
        if len(self.log) > 4 and loss - self.log[-5][1] < 0.005:
            raise Stop("no_delivery")
        return {"ph": now, "time_s": t, "bottle_loss_g": loss, "cup_gain_g": loss}


def mass_balance(log):
    """Least squares of loss - gain on time and loss: (evaporation g/s, leak share, rms g)."""
    tt = sum(t * t for t, _, _ in log)
    tl = sum(t * x for t, x, _ in log)
    ll = sum(x * x for _, x, _ in log)
    td = sum(t * (x - g) for t, x, g in log)
    ld = sum(x * (x - g) for _, x, g in log)
    det = tt * ll - tl * tl
    if len(log) < 5 or det <= 1e-9 * tt * ll:
        raise Stop("balance_undetermined")
    rate, leak = (td * ll - ld * tl) / det, (ld * tt - td * tl) / det
    rms = math.sqrt(sum((x - g - rate * t - leak * x) ** 2 for t, x, g in log) / (len(log) - 2))
    return rate, leak, rms


def hydroxide_scale(curves, base_mmol_per_g, water_ml=50.0, start_ph=9.2):
    """Measured over nominal free hydroxide from the blanks: covers temperature and slope."""
    slopes = []
    for curve in curves:
        points = [(10 ** (p - 14) * (water_ml + m), m * base_mmol_per_g) for m, p in curve if p >= start_ph]
        if len(points) < 3:
            raise Stop("tail_too_short")
        mx, my = mean(x for x, _ in points), mean(y for _, y in points)
        slopes.append(sum((x - mx) * (y - my) for x, y in points) / sum((x - mx) ** 2 for x, _ in points))
    scale = mean(slopes)
    if not 0.5 <= scale <= 2.0:
        raise Stop("hydroxide_scale")
    return scale
