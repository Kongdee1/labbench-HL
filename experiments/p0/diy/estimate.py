"""Offline dimensions and speed screening, mm and mm/s. No device IO."""

import argparse
from math import isfinite
import json
from .layout import SPEC, B, bounds


def calculate(space, speed):
    if (
        len(space) != 3
        or len(speed) != 3
        or any(not isfinite(x) or x <= 0 for x in (*space, *speed))
    ):
        raise ValueError("XYZ must be finite and positive")
    result = bounds(space)
    checks = []
    for i, (axis, size, v) in enumerate(zip(SPEC["axes"], space, speed)):
        rpm = 60 * v / axis["lead_mm"]
        reserve = (axis["stroke_mm"] - size) / 2
        needed = (
            SPEC["reserve_mm"]
            + SPEC["latency_ms"] * 0.001 * v
            + v * v / (2 * SPEC["design_decel_mm_s2"][i])
        )
        if v > axis["catalog_mm_s"] or rpm > SPEC["motor_rpm"] or reserve < needed:
            raise ValueError(f"{axis['id']} 行程、转速或停车余量不足")
        checks.append(
            dict(
                axis=axis["id"],
                rpm=round(rpm, 1),
                available_mm=reserve,
                required_mm=round(needed, 2),
            )
        )
    if result["side_reserve_mm"] < checks[0]["required_mm"]:
        raise ValueError("夹爪侧向空间不足")
    if result["high_mm"][2] - result["low_mm"][2] > B["planning_height_mm"]:
        raise ValueError("竖向空间不足")
    return dict(
        axes=checks,
        layout=result,
        swept_mm=[b - a for a, b in zip(result["low_mm"], result["high_mm"])],
        simulation_only=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--space", nargs=3, type=float, default=SPEC["usable_mm"])
    parser.add_argument("--speed", nargs=3, type=float, default=SPEC["free_mm_s"])
    args = parser.parse_args()
    try:
        print(json.dumps(calculate(args.space, args.speed), indent=2))
    except ValueError as e:
        parser.error(str(e))
