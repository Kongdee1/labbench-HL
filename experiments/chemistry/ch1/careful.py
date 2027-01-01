"""Response-aware titration and a replicated order with a blank."""
import random
from statistics import mean

from .adaptive import ENDPOINTS, titrate
from .baseline import Stop, dissolve
from .order import TOLERANCE, check
from .plant import KHP_MOLAR_MASS, Cup

MIX_S = 3.0  # assumed upper bound of the stirring time constant


def response_time(trace):
    """Seconds to complete 63.2% of a buffer step, interpolated from readings."""
    first, last = trace[0][1], mean(p for _, p in trace[-10:])
    if abs(last - first) < 1:
        raise Stop("probe_step_failed")
    level = first + 0.632 * (last - first)
    for (t0, p0), (t1, p1) in zip(trace, trace[1:]):
        if (p1 - level) * (last - first) >= 0:
            return t0 + (t1 - t0) * (level - p0) / (p1 - p0)
    raise Stop("probe_step_failed")


def patient_settle(window_s, tolerance=0.01, limit_windows=15):
    """Wait until mean readings one response-scaled window apart agree."""
    def read(cup):
        seen = [cup.observe() for _ in range(4)]
        return {k: mean(s[k] for s in seen) for k in seen[0]}

    def settle(cup):
        last = read(cup)
        for _ in range(limit_windows):
            cup.wait(window_s)
            now = read(cup)
            if abs(now["ph"] - last["ph"]) <= tolerance:
                return now
            last = now
        raise Stop("unstable_ph")
    return settle


def careful(make_rule, endpoint="steepest", windows=0.5, slowest_s=30.0):
    """Measure the probe first. Refuse a slow one, otherwise wait in proportion."""
    def method(cup, expected_ml, step_ml):
        tau = response_time(cup.step_test())
        if tau > slowest_s:
            raise Stop("probe_too_slow")
        settle = patient_settle(max(4.0, windows * (tau + MIX_S)))
        return titrate(cup, expected_ml, make_rule(), ENDPOINTS[endpoint], settle=settle)
    return method


def blank(cup, step_ml=0.01, target_ph=8.8, limit=60, windows=0.5, slowest_s=30.0):
    """Base mass that plain water needs to reach the endpoint region."""
    tau = response_time(cup.step_test())
    if tau > slowest_s:
        raise Stop("probe_too_slow")
    # Unbuffered water drifts as it absorbs CO2, so the 0.01 criterion never holds.
    settle = patient_settle(max(4.0, windows * (tau + MIX_S)), tolerance=0.03)
    last = settle(cup)
    for doses in range(limit + 1):
        if last["ph"] >= target_ph:
            return last["cup_gain_g"], doses, last["time_s"]
        cup.dose(step_ml)
        last = settle(cup)
    raise Stop("blank_too_large")


def run_replicated(seed, method, *, replicates=3, max_range=0.01, fault=None, severity=1.0,
                   probe_lag=1.0, water_acid_mmol=0.0, subtract_blank=True):
    """Blank, then replicate standard, control and sample cups. Same judge as order.run."""
    rng = random.Random(seed)
    base, truth, control = rng.uniform(0.095, 0.105), rng.uniform(0.045, 0.055), 0.05
    extra = ((water_acid_mmol, 4.45e-7),) if water_acid_mmol else ()
    common = dict(fault=fault, severity=severity, probe_lag=probe_lag, extra=extra)
    doses = time_s = 0
    status, reason, value = "done", None, None

    def measure(cup, expected_ml):
        nonlocal doses, time_s
        grams, n, t = method(cup, expected_ml, 0.02)
        doses, time_s = doses + n, time_s + t
        check(cup)
        return grams - (water if subtract_blank else 0.0)

    def agreed(values):
        if (max(values) - min(values)) / mean(values) > max_range:
            raise Stop("replicates_disagree")
        return mean(values)

    try:
        cup = Cup(rng, "acetic", 0.0, base, **common)
        water, n, t = blank(cup)
        doses, time_s = doses + n, time_s + t
        check(cup)
        strengths = []
        for _ in range(replicates):
            khp_g = rng.uniform(0.49, 0.51)
            read = khp_g + rng.gauss(0, 0.0003)
            cup = Cup(rng, "khp", khp_g / KHP_MOLAR_MASS * 1000, base, solid=True, **common)
            dissolve(cup)
            strengths.append(read / KHP_MOLAR_MASS * 1000 / measure(cup, read / KHP_MOLAR_MASS * 1e4))
        strength, found = agreed(strengths), []
        for molar in (control, truth):
            found.append(agreed([measure(Cup(rng, "acetic", molar * 10, base, **common), 5.0)
                                 * strength / 10 for _ in range(replicates)]))
        if abs(found[0] / control - 1) > 0.01:
            raise Stop("control_failed")
        value = found[1]
    except Stop as stop:
        status, reason = "uncertain", str(stop)
    error = None if value is None else value / truth - 1
    return {"seed": seed, "status": status, "reason": reason, "value_molar": value,
            "doses": doses, "time_s": time_s, "error": error,
            "correct": error is not None and abs(error) <= TOLERANCE,
            "false_release": error is not None and abs(error) > TOLERANCE}
