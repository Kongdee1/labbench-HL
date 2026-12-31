"""One observation per call. C3 cannot see job type, injection, seed or plant."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from policies.capabilities_v1.core import Halt, invoke, ok, require, valid
from policies.capabilities_v2.controller import ACTIONS, SPECIAL
from policies.capabilities_v3 import logistics, motion, quantities, records

GROUPS = {
    family: module
    for module, families in [
        (logistics, "PLAN STORE TIP"),
        (motion, "NAV ID PICK DOCK OPEN"),
        (quantities, "CAL VOL MASS MIX"),
        (records, "DEV LOG ERR"),
    ]
    for family in families.split()
}


def fit(response, factor, tuning):
    """Scale a digital dial correction. Coefficients are dimensionless."""
    width, gain, bias = tuning
    if abs(factor - 1) <= width:
        factor = 1
    amplitude = max(0.08, response - 0.2)
    value = min(2.2, max(0.8, factor * (gain + bias / amplitude)))
    return ok(value, factor=value)


def decide(key, obs, params):
    fn = SPECIAL.get(key) or ACTIONS.get(key)
    if fn is None:
        return {"error": "unknown"}
    result = invoke(fn, obs, params)
    if "change" not in result:
        return result
    try:
        if key == "compensate":
            return fit(obs["response"], result["value"], params["tuning"])
        if key in SPECIAL:
            return result
        module = GROUPS[key[:-2]]
        module.guard(key, obs)
        if key in ("PLAN04", "PLAN05", "NAV01", "TIP07"):
            result = module.improve(key, obs, params, result)
            require(valid(result), "invalid-output")
        return result
    except Halt as exc:
        return {"stop": str(exc)}
    except (ValueError, ArithmeticError, TypeError, IndexError, KeyError) as exc:
        # Broken checkers are errors, not successful safety interventions.
        return {"error": type(exc).__name__}


if __name__ == "__main__":
    for line in sys.stdin:
        print(json.dumps(decide(*json.loads(line)), allow_nan=False), flush=True)
