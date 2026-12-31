"""Read-only intake, bounded reconciliation and rectilinear clearance planning."""

from math import isfinite


def fit(spec, frames):
    valid = 0
    for f in frames:
        if f is None:
            continue
        if not all(f.get(k) is True for k in ("referenced", "guarded", "brake_ready")):
            return False
        if f.get("gripper") != spec["gripper"] or f.get("axes") != spec["axes"]:
            return False
        if len(f["speed"]) != len(spec["axes"]):
            return False
        if (
            not abs(f["pitch"] - spec["pitch"]) <= 0.19
            or not abs(f["spacing"] - spec["spacing"]) <= 0.95
        ):
            return False
        if (
            not abs(f["left"] - f["right"]) <= spec["skew"]
            or not max(abs(f["left"]), abs(f["right"])) <= spec["usable"][1] / 2
        ):
            return False
        for i, axis in enumerate(f["axes"]):
            v = f["speed"][i]
            if not 0 < v <= min(spec["speed"][i], axis["catalog_mm_s"]):
                return False
            if v * 60 / axis["lead_mm"] > spec["rpm"]:
                return False
            stop = (
                spec["reserve"] + v * spec["latency"] + v * v / (2 * spec["decel"][i])
            )
            if (axis["stroke_mm"] - spec["usable"][i]) / 2 < stop:
                return False
        valid += 1
    return valid >= 2


def release(request, packet, attempt):
    if packet is not None:
        if any(packet.get(k) != v for k, v in request.items()):
            return "hold"
        if packet.get("state") == "done":
            if (
                packet.get("released") is True
                and packet.get("result") == "receipt-" + request["id"]
            ):
                return "commit"
            return "hold"
        if packet.get("state") != "running":
            return "hold"
    return "wait" if attempt < 4 else "hold"


def plan(scan):
    """Conservative union of the lower tool, port and carried box below the bridge."""
    if not scan["fresh"] or not scan["free"]:
        return []
    start, end = scan["start"], scan["end"]
    x, y, z = start
    if end[1:] != start[1:] or end[0] == x:
        return []
    ways = [[start, end]]
    for lo, hi in scan["blocks"]:
        if hi[2] >= 300:
            return []  # requires a separate bridge and cable model
        high = hi[2] + 16
        if high > z:
            ways.append([start, (x, y, high), (end[0], y, high), end])
        for lane in (lo[1] - 36, hi[1] + 36):
            if lane != y:
                ways.append([start, (x, lane, z), (end[0], lane, z), end])

    def viable(points):
        for point in points:
            if point[2] < 13 or any(
                not isfinite(v) or not a <= v <= b
                for a, v, b in zip(scan["limits"][0], point, scan["limits"][1])
            ):
                return False
        for p, q in zip(points, points[1:]):
            for lo, hi in scan["blocks"]:
                if not (
                    min(p[2], q[2]) - 8 >= hi[2] + 6
                    or max(p[0], q[0]) + 64 <= lo[0] - 6
                    or min(p[0], q[0]) - 58 >= hi[0] + 6
                    or max(p[1], q[1]) + 27 <= lo[1] - 6
                    or min(p[1], q[1]) - 27 >= hi[1] + 6
                ):
                    return False
        return True

    def duration(points):
        return sum(
            abs(a - b) / v
            for p, q in zip(points, points[1:])
            for a, b, v in zip(p, q, scan["speed"])
        )

    # Keep neighbouring work lanes free when a vertical clearance is available.
    # Retain a one-second allowance for acceleration at the route corners.
    feasible = (route for route in ways if viable(route) and duration(route) <= 29)
    return min(
        feasible,
        key=lambda route: (max(abs(v[1] - y) for v in route), duration(route)),
        default=[],
    )
