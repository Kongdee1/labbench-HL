"""Sensor-only, provisional low-load simulated lid head."""

from experiments.p1.v1.policies.adaptive import press as advance


def press(angle, z, load):
    if angle == 0 and load >= 4.7:
        return None
    return advance(angle, z, load)
