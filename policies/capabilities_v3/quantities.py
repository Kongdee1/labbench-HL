"""Additional consistency checks on accepted virtual instrument reports.

C1 still enforces all numerical tolerances. These stateless checks use only
the current observation. Audits and any simulated ground truth stay outside.
"""

from itertools import accumulate, pairwise
from statistics import mean

from policies.capabilities_v1.core import require
from .logistics import identifier


def _numbers(*values):
    # In Python True can otherwise act as a reading of 1, including in sums.
    require(all(type(v) in (int, float) for v in values), "numeric-field")


def _ids(*values):
    require(all(map(identifier, values)), "identity")


def _samples(values):
    require(isinstance(values, list) and values, "samples")
    _numbers(*values)


def _flag(value, expected):
    require(type(value) in (bool, int) and value == expected, "binary-signal")


def _combo(combo):
    require(isinstance(combo, list) and len(combo) == 5, "binding")
    _ids(*combo)


def _curve(curve):
    _combo(curve["combo"])
    _ids(curve["version"])
    _samples(curve["span"])
    _numbers(curve["slope"], curve["offset"], curve["expires"])
    # The bottom of the published interval must map to a positive dial value.
    require(curve["expires"] > 0 and curve["offset"] < curve["span"][0], "curve-domain")


def guard(code, obs):
    """Veto incoherent evidence after the original action accepted it."""
    o = obs
    match code:
        case "CAL01":
            _samples(o["span"])
            require(len(o["span"]) == 2, "interval")
            for combo in o["certified"]:
                _combo(combo)
        case "CAL02":
            _ids(o["ref"])
            _flag(o["isolated"], True)
            _samples(o["before"])
            _samples(o["after"])
            _numbers(o["correction_mg"])
            # A correction alone must not be the only evidence of a gain.
            require(mean(o["after"]) > mean(o["before"]), "raw-increment")
        case "CAL03":
            _ids(o["source"])
            _numbers(o["net_mg"], o["rho"], o["u_mass"], o["u_rho"], o["temperature"])
            # Conservative guard if either positive operand is unresolved.
            require(
                o["net_mg"] > o["u_mass"] and o["rho"] > o["u_rho"],
                "uncertain-reference",
            )
        case "CAL04":
            _combo(o["combo"])
            _ids(o["version"])
            _flag(o["approved"], True)
            _numbers(o["now"], o["expires"])
            require(o["now"] >= 0, "clock")
            for x, y in o["points"] + o["checks"]:
                _numbers(x, y)
                require(x > 0 and y > 0, "curve-domain")
            # Repeated readings at one location cannot stand in for two
            # independent interior check locations.
            require(len({x for x, _ in o["checks"]}) >= 2, "check-coverage")
        case "VOL01":
            _ids(o["source"], o["destination"], o["well"])
            _numbers(o["amount"], o["tolerance"])
            require(o["amount"] > o["tolerance"], "zero-in-range")
        case "VOL02":
            _numbers(o["now"])
            require(o["now"] >= 0, "clock")
            _samples(o["amounts"])
            _combo(o["combination"])
            seen = {}
            for curve in o["curves"]:
                _curve(curve)
                key = tuple(curve["combo"]), curve["version"]
                require(seen.setdefault(key, curve) == curve, "conflicting-version")
        case "VOL03":
            _samples(o["level"])
            _numbers(
                o["area"],
                o["dead_ul"],
                o["capacity_ul"],
                o["occupied_ul"],
                o["amount_ul"],
            )
        case "VOL04":
            _flag(o["mounted"], True)
            _numbers(o["ticks"])
            _samples(o["position"])
            _samples(o["response"])
            require(min(o["position"]) >= 0, "negative-stroke")
        case "VOL05":
            _ids(o["destination"], o["observed"])
            _flag(o["drip"], False)
            _numbers(o["travel"])
            _samples(o["signal"])
            # Same normalized response channel as VOL04 and VOL06.
            require(max(o["signal"]) <= 0.9, "signal-range")
        case "VOL06":
            _curve(o["curve"])
            _ids(o["receiver"], o["scan"])
            _flag(o["air_gap"], False)
            _numbers(o["now"], o["ticks"], o["signal"])
            require(o["now"] >= 0, "clock")
        case "VOL08" | "VOL09":
            _ids(o["source"] if code == "VOL08" else o["receiver"])
            plan = o["targets"] if code == "VOL08" else o["sources"]
            _numbers(o["tolerance"], *plan.values())
            require(min(plan.values()) > 0, "nonpositive-request")
            for key, place, amount in o["events"]:
                _ids(key, place)
                _numbers(amount)
        case "VOL10":
            _numbers(
                o["before"], o["removed"], o["after_out"], o["added"], o["after_in"]
            )
            require(
                isinstance(o["route"], list) and len(o["route"]) == 2, "route-length"
            )
            _ids(*o["route"])
            require(
                o["before"] >= o["removed"] > 0 and o["added"] > 0, "empty-transfer"
            )
        case "VOL11":
            _ids(o["port"], o["source"], o["receiver"])
            _flag(o["closed"], True)
            _flag(o["collision"], False)
            _numbers(o["offset"], o["record"][3])
            require(len(o["record"]) == 4 and o["source"] != o["receiver"], "endpoint")
        case "MASS01":
            _samples(o["tare"])
            _samples(o["standard"])
            _numbers(o["certified_mg"], o["capacity"])
            require(
                max(o["tare"]) < o["capacity"]
                and mean(o["standard"]) > mean(o["tare"]),
                "reference-gain",
            )
        case "MASS02":
            _flag(o["contact"], False)
            _numbers(o["time_s"], o["tare"])
            _samples(o["series"])
            require(mean(o["series"]) > o["tare"], "net-gain")
        case "MASS03":
            _ids(o["receiver"], o["observed"])
            _numbers(
                o["net"],
                o["independent"],
                o["target"],
                o["tolerance"],
                o["reference_bias"],
            )
            require(
                min(o["net"], o["independent"], o["target"]) > 0, "nonpositive-delivery"
            )
        case "MASS04":
            _numbers(o["before"], o["after"], o["load"], o["minimum"])
            require(o["load"] <= o["before"], "stock-overdraw")
        case "MASS05":
            _numbers(o["load"], o["goal"], o["net"], o["tolerance"])
            _samples(o["pulses"])
            require(
                type(o["limit"]) is int and len(o["pulses"]) <= o["limit"],
                "pulse-budget",
            )
            require(0 < o["net"] <= o["load"] and o["goal"] > 0, "invalid-delivery")
            # C1 returns on the first success. A completed trace must not
            # contain unaccounted pulses after that point.
            for part in accumulate(o["pulses"][:-1]):
                require(abs(part - o["goal"]) > o["tolerance"], "post-completion")
        case "MIX01":
            for group in ("phase", "drive", "clearance"):
                _samples(o[group])
            require(all(a < b for a, b in pairwise(o["drive"])), "drive-stall")
        case "MIX02":
            _flag(o["slip"], False)
            for trace in (o["target"], o["path"]):
                for point in trace:
                    _samples(point)
                    require(len(point) == 2, "planar")
                require(any(point != trace[0] for point in trace), "stationary")
        case "MIX03":
            for bit in o["latches"]:
                _flag(bit, True)
            for trace in (o["requested"], o["angles"]):
                _samples(trace)
                require(max(trace) > min(trace), "stationary")
        case "MIX04":
            _samples(o["force"])
            _samples(o["offset"])
            _numbers(o["dt"])
        case "MIX05":
            require(type(o["cycles"]) is int, "cycle-count")
            for key, tool, sent, returned, bubble in o["records"]:
                _ids(key, tool)
                _numbers(sent, returned)
                _flag(bubble, False)
                require(returned > 0, "empty-return")
        case "MIX07":
            _flag(o["uniform"], True)
            _ids(*o["components"])
            _numbers(*o["components"].values(), *o["reference"].values())
            require(
                all(0 <= v <= 1 for v in o["reference"].values()), "invalid-fraction"
            )
        case _:
            require(False, "unknown-quantity")
