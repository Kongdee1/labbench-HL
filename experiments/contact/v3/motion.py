"""Nominal jig coordinates only. No simulated sample pose or visual oracle."""

import numpy as np
from labbench.api import Action
from .model import SOURCE, TARGET, BASE, D, profile


def plan(name):
    p = profile(name)
    if "grid" in p:
        width = p["upper_width"]
        pickup = 5.95
    else:
        width = p["diameter"]
        pickup = p["height"] - p["cap_h"] - (10 if "tab_span" in p else 29)
    bottom = BASE + pickup
    opened = width + 10
    closed = width - 3.2
    high = bottom + 56

    def act(x, z, gap):
        return Action(x / 1000, 0, z / 1000, gap / 1000)

    return [
        ("start", act(SOURCE, bottom + 12, opened), 0.35),
        ("approach", act(SOURCE, bottom, opened), 0.15),
        ("close", act(SOURCE, bottom, closed), 0.20),
        ("lift", act(SOURCE, high, closed), 1.10),
        ("transfer", act(TARGET, high, closed), 0.20),
        ("seat", act(TARGET, bottom + 0.65, closed), 0.15),
        ("release", act(TARGET, bottom + 0.65, opened), 0.18),
        ("retreat", act(TARGET, bottom + 14, opened), 0.50),
    ]


def trajectory(name, dt):
    # Linear ramps at both ends, bounded speed in the middle.
    speed = np.array(D["speed"]) / 1000
    previous = None
    for phase, action, hold in plan(name):
        goal = np.array([action.x, action.y, action.z, action.gap / 2, action.gap / 2])
        if previous is not None:
            ramp = 0.1
            cruise = float(max(abs(goal - previous) / speed))
            total = cruise + ramp
            t = (
                np.arange(1, int(np.ceil(total * 1000 - 1e-9)) * round(0.001 / dt) + 1)
                * dt
            )
            edge = np.minimum(t, np.maximum(0, total - t))
            distance = np.where(edge < ramp, edge**2 / (2 * ramp), edge - ramp / 2)
            fraction = np.where(
                t <= total / 2, distance / cruise, 1 - distance / cruise
            )
            for command in previous + (goal - previous) * fraction[:, None]:
                yield phase, command
        for _ in range(round(hold / dt)):
            yield phase, goal
        previous = goal
