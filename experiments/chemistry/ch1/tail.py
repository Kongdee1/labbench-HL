"""Read the curve after the endpoint and bound the very weak acid it could hide.

The idea follows the read-curve skill in policies/cerebellum_v1: use all points,
carry the uncertainty through to the answer, and refuse when it is too large.
Not seeing an anomaly is not evidence that there is none.
"""
import math
from statistics import mean, stdev

from .baseline import Stop

CROSS_PH, TAIL_FROM, TAIL_END = 8.8, 10.2, 10.7


def crossing(curve, ph=None):
    """Mass at which the curve first passes one fixed pH, the same for blank and sample.

    Past the rise the added base shows up as free hydroxide, so interpolation is
    linear in 10**pH there. A constant probe offset cancels out.
    """
    ph = ph or CROSS_PH
    for (x0, p0), (x1, p1) in zip(curve, curve[1:]):
        if p0 < ph <= p1:
            share = (ph - p0) / (p1 - p0)
            if p0 >= 8.0:
                share = (10 ** ph - 10 ** p0) / (10 ** p1 - 10 ** p0)
            return x0 + share * (x1 - x0)
    raise Stop("endpoint_not_bracketed")


def blank_curve(cup, settle, step_ml=0.01, limit=80):
    """Titrate plain water in fine steps past the crossing."""
    seen = settle(cup)
    curve = [(seen["cup_gain_g"], seen["ph"])]
    while curve[-1][1] < 9.3:
        if len(curve) > limit:
            raise Stop("blank_too_large")
        cup.dose(step_ml)
        seen = settle(cup)
        curve.append((seen["cup_gain_g"], seen["ph"]))
    return curve


def extend(cup, settle, curve, step_ml=0.06, limit=40):
    """Keep adding small amounts until pH 10.7 with two tail points, appending to the curve."""
    for _ in range(limit):
        if curve[-1][1] >= TAIL_END and sum(p >= TAIL_FROM for _, p in curve) >= 2:
            return curve
        cup.dose(step_ml)
        seen = settle(cup)
        if abs(seen["bottle_loss_g"] - seen["cup_gain_g"]) > 0.01 + 0.004 * seen["bottle_loss_g"]:
            raise Stop("mass_mismatch")
        curve.append((seen["cup_gain_g"], seen["ph"]))
    raise Stop("tail_not_reached")


def late_uptake(curve, offset, base_mmol_per_g=0.0996, water_ml=50.0, scale=1.0, start_ph=None):
    """Base in mmol taken up after start_ph beyond free hydroxide, mean over the tail.

    From the crossing it sees any acid left there. From pH 9.4 it ignores acids
    near pKa 7, which are used up by then, and keeps those near pKa 11.
    """
    curve = [(m, p - offset) for m, p in curve]
    start_ph = start_ph or CROSS_PH
    start = crossing(curve, start_ph)
    free = lambda mass, ph: scale * 10 ** (ph - 14) * (water_ml + mass)
    first = free(start, start_ph)
    found = [(m - start) * base_mmol_per_g - (free(m, p) - first) for m, p in curve if p >= TAIL_FROM]
    if len(found) < 2:
        raise Stop("tail_too_short")
    return mean(found)


def excess_bound(samples, references, floor_mmol, factor):
    """Upper bound in mmol on what the samples take up beyond the references."""
    spread = lambda v: max(floor_mmol, stdev(v)) / math.sqrt(len(v))
    return mean(samples) - mean(references) + factor * math.hypot(spread(samples), spread(references))


def hidden_bound(samples, blanks, acid_mmol, floor_mmol, factor):
    """Estimate and upper bound of the hidden acid as a share of the sample acid."""
    spread = lambda v: max(floor_mmol, stdev(v)) / math.sqrt(len(v))
    share = (mean(samples) - mean(blanks)) / acid_mmol
    return share, share + factor * math.hypot(spread(samples), spread(blanks)) / acid_mmol
