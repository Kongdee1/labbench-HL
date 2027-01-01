"""Fixed-step reference titration. Uses public observations only."""


class Stop(Exception):
    """Evidence is missing or contradictory. The order must not report a value."""


def settle(cup, tolerance=0.01, limit_s=180):
    """Wait until two readings 4 s apart agree."""
    start = last = cup.observe()
    while True:
        cup.wait(4)
        now = cup.observe()
        if abs(now["ph"] - last["ph"]) <= tolerance:
            return now
        if now["time_s"] - start["time_s"] > limit_s:
            raise Stop("unstable_ph")
        last = now


def dissolve(cup, limit_s=600):
    clear = 0
    while cup.observe()["time_s"] < limit_s:
        clear = clear + 1 if cup.observe()["turbidity"] < 0.002 else 0
        if clear == 3:
            return
        cup.wait(5)
    raise Stop("not_dissolved")


def titrate(cup, expected_ml, step_ml, limit=400):
    """Return base mass at the steepest rise, number of additions and elapsed time."""
    cup.dose(0.8 * expected_ml)
    curve, doses = [], 1
    while True:
        seen = settle(cup)
        loss, gain = seen["bottle_loss_g"], seen["cup_gain_g"]
        if abs(loss - gain) > 0.01 + 0.004 * loss:
            raise Stop("mass_mismatch")
        curve.append((gain, seen["ph"]))
        if seen["ph"] >= 10.3:
            break
        if doses >= limit:
            raise Stop("dose_limit")
        cup.dose(step_ml * (5 if seen["ph"] < 6.7 else 1))
        doses += 1
    slopes = [((b[1] - a[1]) / max(b[0] - a[0], 1e-3), (a[0] + b[0]) / 2)
              for a, b in zip(curve, curve[1:])]
    if len(slopes) < 3:
        raise Stop("curve_too_short")
    peak = max(range(len(slopes)), key=lambda i: slopes[i][0])
    near = slopes[max(0, peak - 1):peak + 2]
    endpoint = sum(s * m for s, m in near) / sum(s for s, _ in near)
    return endpoint, doses, seen["time_s"]
