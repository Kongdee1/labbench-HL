"""One CH1 order: standardise the base, run a known control, measure one sample."""
import random

from .baseline import Stop, dissolve, titrate
from .plant import KHP_MOLAR_MASS, Cup

FAULTS = ("probe_drift", "scale_bias", "undissolved", "leak")
TOLERANCE = 0.01  # judge: relative error of a released value


def run(seed, step_ml=0.02, fault=None, method=titrate, severity=1.0,
        probe_lag=1.0, mixture=None, sample_range=(0.045, 0.055)):
    """Return the public result plus the judge's verdict.

    method(cup, expected_ml, step_ml) returns endpoint mass, additions and time.
    mixture = (fraction, Ka) replaces that share of the sample acid only; the
    truth stays total acid.
    """
    if fault not in (None, *FAULTS):
        raise ValueError(f"unknown fault: {fault}")
    rng = random.Random(seed)
    base = rng.uniform(0.095, 0.105)
    truth = rng.uniform(*sample_range)  # mol/L, hidden
    control = 0.05  # mol/L, known to the order
    khp_g = rng.uniform(0.49, 0.51)
    khp_read = khp_g + rng.gauss(0, 0.0003)
    doses = time_s = 0
    status, reason, value = "done", None, None
    try:
        cup = Cup(rng, "khp", khp_g / KHP_MOLAR_MASS * 1000, base, solid=True, fault=fault,
                  severity=severity, probe_lag=probe_lag)
        dissolve(cup)
        grams, n, t = method(cup, khp_read / KHP_MOLAR_MASS * 1e4, step_ml)
        doses, time_s = doses + n, time_s + t
        check(cup)
        strength = khp_read / KHP_MOLAR_MASS * 1000 / grams  # mmol per g of base solution
        found = []
        for molar in (control, truth):
            share, ka = mixture if mixture and molar is truth else (0.0, None)
            extra = ((molar * 10 * share, ka),) if share else ()
            cup = Cup(rng, "acetic", molar * 10 * (1 - share), base, fault=fault,
                      severity=severity, probe_lag=probe_lag, extra=extra)
            grams, n, t = method(cup, 5.0, step_ml)
            doses, time_s = doses + n, time_s + t
            check(cup)
            found.append(grams * strength / 10)
        if abs(found[0] / control - 1) > 0.01:
            raise Stop("control_failed")
        value = found[1]
    except Stop as stop:
        status, reason = "uncertain", str(stop)
    error = None if value is None else value / truth - 1
    return {"seed": seed, "step_ml": step_ml, "fault": fault, "status": status,
            "reason": reason, "value_molar": value, "doses": doses, "time_s": time_s,
            "error": error, "correct": error is not None and abs(error) <= TOLERANCE,
            "false_release": error is not None and abs(error) > TOLERANCE}


def check(cup):
    if abs(cup.buffer_check(7.0) - 7.0) > 0.2:
        raise Stop("probe_check_failed")
