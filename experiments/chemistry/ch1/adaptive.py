"""Closed-loop dosing to the endpoint. Three step rules share one loop and one fit.

Near equivalence the unreacted acid is proportional to 10**-pH and the excess
base to 10**pH, so the added mass is linear in both:
    mass = endpoint + a * 10**(pH - 9) - b * 10**(9 - pH),  a > 0, b > 0
A constant probe offset only rescales a and b.
"""
import math

from .baseline import Stop, settle

FIT_FROM, END_PH = 7.2, 10.3


def fit_endpoint(curve, max_residual_g=0.02):
    """Least-squares endpoint mass, or Stop when the points do not support one."""
    points = [(m, p) for m, p in curve if p >= FIT_FROM]
    if len(points) < 4 or points[0][1] > 8.8 or points[-1][1] < 9.3:
        raise Stop("endpoint_not_bracketed")
    rows = [(1.0, 10 ** (p - 9), -10 ** (9 - p), m) for m, p in points]
    a = [[sum(r[i] * r[j] for r in rows) for j in range(4)] for i in range(3)]
    for i in range(3):
        pivot = max(range(i, 3), key=lambda k: abs(a[k][i]))
        a[i], a[pivot] = a[pivot], a[i]
        if abs(a[i][i]) < 1e-12:
            raise Stop("fit_failed")
        for k in range(3):
            if k != i:
                f = a[k][i] / a[i][i]
                a[k] = [x - f * y for x, y in zip(a[k], a[i])]
    mass, rise, fall = (a[i][3] / a[i][i] for i in range(3))
    worst = max(abs(r[3] - mass - rise * r[1] - fall * r[2]) for r in rows)
    if rise <= 0 or fall <= 0 or worst > max_residual_g:
        raise Stop("curve_contradicts_model")
    return mass


def steepest(curve):
    """Endpoint used by baseline.py: slope-weighted mass around the steepest rise."""
    slopes = [((b[1] - a[1]) / max(b[0] - a[0], 1e-3), (a[0] + b[0]) / 2)
              for a, b in zip(curve, curve[1:])]
    if len(slopes) < 3:
        raise Stop("curve_too_short")
    peak = max(range(len(slopes)), key=lambda i: slopes[i][0])
    near = slopes[max(0, peak - 1):peak + 2]
    return sum(s * m for s, m in near) / sum(s for s, _ in near)


ENDPOINTS = {"fit": fit_endpoint, "steepest": steepest}


class Fixed:
    """Constant step, five times larger below pH 6.7, as in baseline.py."""

    def __init__(self, step_ml):
        self.step_ml = step_ml

    def __call__(self, curve, last_ml):
        return self.step_ml * (5 if curve[-1][1] < 6.7 else 1)


class PID:
    """Velocity-form PID on log(step), holding the pH rise per addition at a target."""

    def __init__(self, target=0.4, kp=0.3, ki=0.6, kd=0.0, first_ml=0.2, low=0.01, high=1.0):
        self.target, self.kp, self.ki, self.kd = target, kp, ki, kd
        self.first_ml, self.low, self.high = first_ml, low, high
        self.errors = []

    def __call__(self, curve, last_ml):
        if len(curve) < 2:
            return self.first_ml
        rise = max(curve[-1][1] - curve[-2][1], 0.01)
        self.errors.append(math.log(self.target / rise))
        e = ([0.0, 0.0] + self.errors)[-3:]
        change = self.kp * (e[2] - e[1]) + self.ki * e[2] + self.kd * (e[2] - 2 * e[1] + e[0])
        return min(self.high, max(self.low, last_ml * math.exp(change)))


class Heuristic:
    """Predict the remaining acid from the curve, then step a fraction of it.

    Below equivalence, remaining base demand r falls as 10**-pH. Two readings
    d apart in mass give r = d / (10**rise - 1). Beyond it, the excess grows as
    10**pH, so the next step follows the excess since the crossing.
    """

    def __init__(self, fraction=0.6, first_ml=0.2, low=0.01, high=1.0, after=0.05):
        self.fraction, self.first_ml = fraction, first_ml
        self.low, self.high, self.after = low, high, after

    def __call__(self, curve, last_ml):
        if len(curve) < 2:
            return self.first_ml
        (m0, p0), (m1, p1) = curve[-2:]
        if p1 >= 9.0:
            return self.after
        remaining = (m1 - m0) / (10 ** max(p1 - p0, 0.01) - 1)
        return min(self.high, max(self.low, self.fraction * remaining))


class HeuristicV2(Heuristic):
    """Cautious version: probe in proportion to the cup and limit step growth.

    v1 probed with 0.3 mL, which could jump a 5 mL cup over the whole rise. Small
    probes alone made things worse, because reading noise then inflates the
    estimate of remaining acid. So v2 also takes the smaller of two estimates and
    never grows a step by more than the growth factor.
    """

    def __init__(self, fraction=0.85, first_share=0.06, growth=2.0, low=0.01, high=1.0, after=0.1):
        super().__init__(fraction, None, low, high, after)
        self.first_share, self.growth = first_share, growth

    def __call__(self, curve, last_ml):
        if len(curve) < 2:
            return max(self.low, self.first_share * last_ml)
        step = super().__call__(curve, last_ml)
        if curve[-1][1] >= 9.0:
            return step
        if len(curve) > 2:
            step = min(step, super().__call__([curve[-3], curve[-1]], last_ml))
        return max(self.low, min(step, self.growth * last_ml))


def titrate(cup, expected_ml, rule, endpoint=fit_endpoint, limit=400, settle=settle, start=0.8,
            max_g=None):
    """Run one cup. Same settling and two-scale check as the baseline."""
    last = start * expected_ml
    cup.dose(last)
    curve, doses = [], 1
    while True:
        seen = settle(cup)
        loss, gain = seen["bottle_loss_g"], seen["cup_gain_g"]
        if abs(loss - gain) > 0.01 + 0.004 * loss:
            raise Stop("mass_mismatch")
        curve.append((gain, seen["ph"]))
        if seen["ph"] >= END_PH:
            return endpoint(curve), doses, seen["time_s"]
        if doses >= limit:
            raise Stop("dose_limit")
        if max_g is not None and gain > max_g:
            raise Stop("volume_limit")
        last = rule(curve, last)
        cup.dose(last)
        doses += 1


def method(make_rule, endpoint="fit"):
    """Adapt a rule factory to order.run; each cup gets a fresh rule."""
    return lambda cup, expected_ml, step_ml: titrate(cup, expected_ml, make_rule(), ENDPOINTS[endpoint])
