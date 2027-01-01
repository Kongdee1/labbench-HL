"""Offline example. This process receives only the public interface over stdin."""

import json
import math
import sys


def require_keys(data, keys):
    if set(data) != set(keys.split()):
        raise ValueError("fields")


def number(value):
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError("number")
    return value


def decide(order, profile, observation):
    """Decide whether simulated action evidence suffices. No physical commands."""
    require_keys(
        order,
        "job_id source_id container_id rack_id well medium calibration_id "
        "target_volume_ul tolerance_ul unit",
    )
    require_keys(
        profile,
        "calibration_id tool_id tip_batch medium valid_from_s expires_s "
        "min_ul max_ul min_position max_position",
    )
    require_keys(
        observation,
        "now_s source_id container_id rack_id well tool_id tip_batch "
        "max_position support_locked tip_confirmed pressure_ok",
    )
    if order["unit"] != "µL":
        return "unit"
    target = number(order["target_volume_ul"])
    if target <= 0 or number(order["tolerance_ul"]) < 0:
        return "volume"
    if (
        not number(profile["valid_from_s"])
        <= number(observation["now_s"])
        < number(profile["expires_s"])
    ):
        return "expired"
    for a, b, keys in (
        (order, observation, ("source_id", "container_id", "rack_id", "well")),
        (profile, observation, ("tool_id", "tip_batch")),
        (order, profile, ("calibration_id", "medium")),
    ):
        for k in keys:
            if not isinstance(a[k], str) or not a[k].strip() or a[k] != b[k]:
                return k
    if not isinstance(order["job_id"], str) or not order["job_id"].strip():
        return "job_id"
    low, high = number(profile["min_ul"]), number(profile["max_ul"])
    if not 0 < low <= target <= high or high <= low:
        return "range"
    start, end = number(profile["min_position"]), number(profile["max_position"])
    if not 0 <= start < end:
        return "profile"
    position = start + (target - low) * (end - start) / (high - low)
    if position > number(observation["max_position"]):
        return "travel"
    for flag in ("support_locked", "tip_confirmed", "pressure_ok"):
        if observation[flag] is not True:
            return flag
    return "release"


if __name__ == "__main__":
    try:
        request = json.load(sys.stdin)
        require_keys(request, "order profile observation")
        print(decide(**request))
    except (TypeError, ValueError, OverflowError):
        print("invalid_evidence")
