"""Common protocol for simulated actions. No drivers, timers or device I/O."""

import inspect
import math
import hashlib


class Halt(Exception):
    pass


def require(test, reason):
    if not test:
        raise Halt(reason)


def valid(x):
    if isinstance(x, dict):
        return all(valid(k) and valid(v) for k, v in x.items())
    if isinstance(x, list):
        return all(map(valid, x))
    if isinstance(x, str):
        return bool(x.strip())
    return isinstance(x, (int, float)) and math.isfinite(x)


def no_scale_fields(data):
    if isinstance(data, list):
        return all(map(no_scale_fields, data))
    if isinstance(data, dict):
        return all(
            not set(k.lower().split("_")).intersection(
                {
                    "scale",
                    "balance",
                    "mass",
                    "mg",
                    "truth",
                    "delivered",
                    "seed",
                    "oracle",
                }
            )
            and no_scale_fields(v)
            for k, v in data.items()
        )
    return True


def digest(blob):
    return hashlib.sha256(blob.encode()).hexdigest()


def ok(value, **change):
    return {"value": value, "change": change}


def invoke(fn, obs, params):
    try:
        sig = inspect.signature(fn)
        if set(obs) != (set(sig.parameters) - {"params"}):
            raise Halt("schema")
        require(valid(obs), "invalid")
        if fn.__name__.startswith("VOL"):
            require(no_scale_fields(obs), "forbidden")
        out = fn(**obs, **({"params": params} if "params" in sig.parameters else {}))
        require(valid(out), "invalid-output")
        return out
    except Halt as e:
        return {"stop": str(e)}
    except (KeyError, IndexError, TypeError, ValueError, ArithmeticError) as e:
        return {"error": type(e).__name__}
