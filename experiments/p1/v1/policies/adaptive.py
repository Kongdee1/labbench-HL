"""Bounded feedback using instrument packets and local encoder/switch observations."""

from statistics import median
from math import isfinite, dist


def settled(series):
    if len(series) < 8 or any(not isfinite(v) or not 0 < v <= 220000 for v in series):
        return None
    window = series[-8:]
    center = median(window)
    stable = [v for v in window if abs(v - center) <= 2]
    if len(stable) < 7 or abs(median(window[:4]) - median(window[4:])) > 1.5:
        return None
    return median(stable)


def weigh(packets, item, target):
    if len(packets) != 2 or {p["channel"] for p in packets} != {0, 1}:
        return None
    results = []
    for p in packets:
        if (
            not p["tare_clear"]
            or p["contact"]
            or p["overload"]
            or p["item"] != item
            or not 0 <= p["age_s"] <= 0.25
        ):
            return None
        tare, gross, ref = (settled(p[k]) for k in ("tare", "gross", "reference"))
        if None in (tare, gross, ref) or abs(ref - tare - 10000) > 2:
            return None
        results.append(round(gross - tare, 3))
    if abs(results[0] - results[1]) > 2 or any(abs(v - target) > 9 for v in results):
        return None
    return results


def unlock(wait_s, ack):
    if ack:
        return "move"
    return "wait" if wait_s < 0.5 else "hold"


def drive(t, span, position, at_limit, previous):
    if not isfinite(position) or t >= 3:
        return "hold"
    if at_limit:
        if abs(position - span) > 0.5:
            return "hold"
        if previous:
            return "done"
    return "move"


def press(angle, z, load):
    # Reduce angle before descending, then approach in smaller vertical steps.
    if angle == 0 and load >= 18:
        return None
    if z > 3.6:
        return angle, max(3.6, z - 0.015)
    if angle > 0:
        return max(0, angle - (0.09 if load > 2 else 0.18)), z
    return 0, z - (0.004 if load > 0.8 else 0.006)


def register(before, scans, dest, source):
    if set(before) != set("ABC") or {dest, source} != set("AB") or len(scans) != 2:
        return False
    last = None
    for tick, frame in enumerate(scans, 1):
        if (
            not frame
            or frame["tick"] != tick
            or frame["epoch"] != 1
            or frame["reserved"]
        ):
            return False
        occ = frame["occupied"]
        if occ not in ([source], [source, "C"]):
            return False
        xy = frame["xy"]
        if set(xy) != set(before):
            return False
        for k, (x, y) in xy.items():
            if not (abs(x) <= 165 and abs(y) <= 60):
                return False
            if k in occ and dist(before[k], xy[k]) > 1:
                return False
            if last and dist(last[k], xy[k]) > 1:
                return False
            for other, (a, b) in xy.items():
                if k != other and abs(x - a) < 73 and abs(y - b) < 83:
                    return False
        last = xy
    return True
