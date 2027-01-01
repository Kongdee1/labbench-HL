"""Titrate a sample of unknown strength from zero, without an expected volume.

For a weak acid, 10**-pH is proportional to (T - x) / x, where x is the base added
so far and T the total needed. Two readings therefore give T with Ka eliminated:
    T = x0 * x1 * (1 - R) / (x0 - R * x1),  R = 10**(pH0 - pH1)
"""
from .adaptive import steepest, titrate
from .baseline import Stop
from .careful import MIX_S
from .quick import quick_step_test, zoned_settle


def total_needed(first, second):
    """Estimated total base mass from two (mass, pH) readings, or None."""
    (x0, p0), (x1, p1) = first, second
    ratio = 10 ** (p0 - p1)
    bottom = x0 - ratio * x1
    return None if ratio >= 1 or bottom <= 0 else x0 * x1 * (1 - ratio) / bottom


def strong_total(first, second):
    """The same estimate for a strong acid, where 10**-pH is proportional to T - x."""
    (x0, p0), (x1, p1) = first, second
    ratio = 10 ** (p0 - p1)
    return None if ratio >= 1 else x1 + ratio * (x1 - x0) / (1 - ratio)


def excess_ratio(curve, endpoint_g, water_ml=50.0, base_mmol_per_g=0.0996):
    """Base spent after the endpoint over what free hydroxide alone explains.

    Well above 1 means a very weak acid is still being neutralised, so the
    endpoint misses part of the total acid.
    """
    mass, ph = curve[-1]
    return (mass - endpoint_g) * base_mmol_per_g / (10 ** (ph - 14) * (water_ml + mass))


def sharp_blank(cup, settle, step_ml=0.01, target_ph=8.4, limit=60):
    """Base mass at which plain water crosses target_ph, interpolated."""
    last = settle(cup)
    if last["ph"] >= target_ph:
        return last["cup_gain_g"], 0
    for doses in range(1, limit + 1):
        cup.dose(step_ml)
        now = settle(cup)
        if now["ph"] >= target_ph:
            share = (target_ph - last["ph"]) / (now["ph"] - last["ph"])
            return last["cup_gain_g"] + share * (now["cup_gain_g"] - last["cup_gain_g"]), doses
        last = now
    raise Stop("blank_too_large")


def resolved_endpoint(curve):
    """Steepest-rise endpoint, refused when one step jumped across it.

    Without this guard a 1.3 mL jump over the rise was once released with a 10% error.
    """
    for (m0, p0), (m1, p1) in zip(curve, curve[1:]):
        if p0 < 8.5 <= p1 and m1 - m0 > 0.01 + 0.015 * m1:
            raise Stop("endpoint_too_coarse")
    return steepest(curve)


class Seek:
    """Step a fraction of the estimated remainder, with limited growth.

    cautious also takes the strong-acid estimate, which is the smaller one for a
    weak acid, so the same rule serves both.
    """

    def __init__(self, fraction=0.7, growth=2.0, low=0.01, high=2.0, after=0.1,
                 cautious=False, near=None):
        self.cautious, self.near = cautious, near
        self.fraction, self.growth = fraction, growth
        self.low, self.high, self.after = low, high, after

    def __call__(self, curve, last_ml):
        if len(curve) < 2:
            return last_ml
        if curve[-1][1] >= 9.0:
            return self.near if self.near and curve[-1][1] < 9.3 else self.after
        totals = [total_needed(c, curve[-1]) for c in curve[-3:-1]]
        if self.cautious:
            totals.append(strong_total(curve[-2], curve[-1]))
        totals = [t for t in totals if t is not None]
        # No usable estimate: repeat the last step rather than guess a larger one.
        step = self.fraction * (min(totals) - curve[-1][0]) if totals else last_ml
        return min(self.high, max(self.low, min(step, self.growth * last_ml)))


def seek(make_rule=Seek, first_ml=0.1, coarse=0.03, windows=0.5, slowest_s=30.0):
    """Like quick.quick, but ignores the expected volume it is given."""
    def method(cup, expected_ml, step_ml):
        tau = quick_step_test(cup)
        if tau > slowest_s:
            raise Stop("probe_too_slow")
        settle = zoned_settle(max(4.0, windows * (tau + MIX_S)), coarse)
        return titrate(cup, first_ml, make_rule(), resolved_endpoint, settle=settle, start=1.0)
    return method


def by_role(acid_method, standard_method):
    """Use the known-volume method for the weighed standard only."""
    return lambda cup, expected_ml, step_ml: (
        standard_method if expected_ml > 10 else acid_method)(cup, expected_ml, step_ml)
