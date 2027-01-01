"""Additional sensor-only controls for dry virtual stations. No plant imports."""

import sys
import json
from math import isfinite
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from policies.capabilities_v1.core import invoke, ok, require
from policies.capabilities_v1.worker import ACTIONS


def poll(deadline, limit, params):
    require(1 <= limit <= 4 and deadline >= limit, "budget")
    # Four queries within the permitted horizon. The device clock continues
    # running between observations. Never infer release from elapsed time.
    if params["spaced"] and limit > 1:
        frames = [1 + round(i * (deadline - 1) / (limit - 1)) for i in range(limit)]
    else:
        frames = list(range(1, limit + 1))
    return ok(len(frames), frames=frames)


def compensate(response, relaxation, params):
    # Dimensionless pressure sensor readings, no balance or delivered amount.
    require(
        0.2 <= response <= 0.9
        and len(relaxation) >= 3
        and all(0.05 <= v <= 1 for v in relaxation),
        "signal",
    )
    require(max(relaxation) - min(relaxation) < 0.08, "unstable")
    factor = min(2.2, max(0.8, median(relaxation) / 0.35)) if params["adapt"] else 1
    return ok(factor, factor=factor)


def move(position, target, limit):
    require(limit > 0 and all(isfinite(v) for v in [position, target]), "range")
    return ok(min(limit, max(-limit, target - position)), setpoint=target)


SPECIAL = {"poll": poll, "compensate": compensate, "move": move}

if __name__ == "__main__":
    for line in sys.stdin:
        key, obs, params = json.loads(line)
        fn = SPECIAL.get(key) or ACTIONS[key]
        print(json.dumps(invoke(fn, obs, params), allow_nan=False), flush=True)
