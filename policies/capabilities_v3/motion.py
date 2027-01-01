"""Additional consistency checks for simulated planar motion and observation traces.

Run only after C1 accepts an observation. No physical actuator interfaces.
"""

from itertools import combinations, pairwise
from math import dist
from statistics import median

from policies.capabilities_v1.core import ok, require
from .logistics import identifier as _name


def _signal(value):
    # A sensor error code such as 2, -1 or "unknown" is not a positive latch.
    return type(value) in (bool, int) and value == 1


def _xy(*points):
    require(
        all(
            isinstance(p, list)
            and len(p) == 2
            and all(type(v) in (int, float) for v in p)
            for p in points
        ),
        "planar-coordinate",
    )


def _rising(series):
    return series[-1] > series[0] and all(a <= b for a, b in pairwise(series))


def _frame(image):
    require(
        isinstance(image, list)
        and image
        and all(isinstance(row, list) for row in image),
        "gray-frame",
    )
    width = len(image[0])
    require(
        width > 0
        and all(len(row) == width for row in image)
        and all(type(v) is int and 0 <= v <= 255 for row in image for v in row),
        "gray-frame",
    )
    return len(image), width


def _navigation(code, x):
    if code == "NAV01":
        _xy(x["start"], x["goal"])
        require(
            all(_signal(x[k]) for k in ("stowed", "localization", "clear"))
            and dist(x["start"], x["goal"]) <= 18 * 50 + 1,
            "route-budget",
        )
    elif code == "NAV02":
        _xy(x["offset"])
        require(
            _signal(x["brake"]) and all(map(_signal, x["latches"])), "dock-feedback"
        )
    elif code == "NAV03":
        require(_signal(x["cover"]) and _signal(x["latch"]), "transport-lock")
    elif code == "NAV04":
        distances = x["exit_mm"]
        require(
            _signal(x["path_clear"]) and distances[0] == 0 and _rising(distances),
            "departure-trace",
        )
    elif code == "NAV05":
        require(all(r >= 0 for _, _, r in x["obstacles"]), "obstacle-radius")


def _identity(code, x):
    if code == "ID01":
        _xy(x["mark"], x["transform"], x["expected"])
    elif code == "ID02":
        require(
            _name(x["item"])
            and _name(x["carrier"])
            and all(
                len(r) == 5
                and type(r[3]) in (int, float)
                and 0 <= r[3] <= 1
                and isinstance(r[4], str)
                and r[4].strip()
                for r in x["reads"]
            ),
            "scan-evidence",
        )
    elif code == "ID03":
        _xy(x["point"])
        require(all(r >= 0 for _, _, r in x["others"]), "neighbour-radius")
    elif code == "ID04":
        _frame(x["image"])
    elif code == "ID05":
        sizes = {_frame(frame) for frame in x["frames"][: x["budget"]]}
        require(len(sizes) == 1, "camera-size")
    elif code == "ID06":
        rows = x["cells"]
        require(
            _name(x["item"])
            and all(isinstance(row, list) and len(row) == len(rows[0]) for row in rows)
            and sum(row.count(x["item"]) for row in rows) == 1,
            "ambiguous-cell",
        )
    elif code == "ID07":
        _xy(x["location"], x["bounds"])
        require(
            x["moved_at"] >= 0
            and all(0 <= p <= b for p, b in zip(x["location"], x["bounds"])),
            "position-reference",
        )


def _picking(code, x):
    if code == "PICK01":
        require(
            _name(x["item"])
            and all(type(v) in (int, float) for row in x["forces"] for v in row),
            "grip-evidence",
        )
    elif code == "PICK02":
        require(_rising(x["jaw"]) and _rising(x["object_z"]), "lift-reversal")
    elif code == "PICK03":
        _xy(x["goal"], x["bounds"], *x["path"])
        require(
            all(map(_signal, x["held"]))
            and all(0 <= p <= b for p, b in zip(x["goal"], x["bounds"])),
            "transfer-envelope",
        )
    elif code == "PICK04":
        _xy(x["point"], x["seat"])
        require(type(x["load"]) in (int, float), "seat-load")
    elif code == "PICK05":
        require(_rising(x["distances"]), "finger-reversal")
    elif code == "PICK06":
        articles = [v for v in x["spots"].values() if v != "empty"]
        require(
            x["from_slot"] != x["to_slot"]
            and _name(x["item"])
            and all(map(_name, articles))
            and len(set(articles)) == len(articles),
            "slot-identity",
        )
    elif code == "PICK07":
        require(
            _signal(x["withdrawn"])
            and all(
                type(n) in (int, float) for n in [*x["tabs"], x["weight"], x["gap"]]
            ),
            "support-evidence",
        )
    elif code == "PICK08":
        articles = x["stack"] + x["target"]
        require(
            all(map(_name, articles))
            and len(set(articles)) == len(articles)
            and all(type(h) in (int, float) and h > 0 for h in x["heights"].values()),
            "stack-inventory",
        )


def _docking(code, x):
    if code == "DOCK01":
        _xy(x["reference"], *x["reads"])
        # Independent corroboration. Two readings can lie on opposite
        # sides of a coordinate-wise median with no mutually close pair.
        center = [median(axis) for axis in zip(*x["reads"])]
        supporting = [p for p in x["reads"] if dist(center, p) <= 0.2]
        require(
            any(dist(a, b) <= 0.2 for a, b in combinations(supporting, 2)),
            "marker-disagreement",
        )
    elif code == "DOCK02":
        require(
            x["goal"] > 0
            and x["depth"][0] <= 0 < x["depth"][-1]
            and _rising(x["depth"]),
            "entry-trace",
        )
    elif code == "DOCK03":
        require(_signal(x["retreat"]) and x["depth"][0] > 0, "withdrawal-trace")
    elif code == "DOCK04":
        require(
            _signal(x["free"]) and _name(x["tool"]) and _name(x["slot"]), "tool-return"
        )
    elif code == "DOCK05":
        request = x["request"]
        require(
            isinstance(request, list)
            and len(request) == 2
            and all(map(_name, request))
            and all(map(_signal, x["lock"])),
            "tool-batch",
        )
    elif code == "DOCK06":
        _xy(x["wrist"], x["tip"], x["nominal"])


def _opening(code, x):
    if code in ("OPEN01", "OPEN02", "OPEN03", "OPEN04"):
        require(
            _signal(x["limit"])
            and x["span"] > 0
            and x["reads"][0] != x["reads"][-1]
            and all(_signal(x[k]) for k in ("unlocked", "clear", "locked") if k in x),
            "travel-evidence",
        )
    elif code in ("OPEN05", "OPEN06"):
        loads = x["force"]
        require(
            _signal(x["retracted" if code == "OPEN05" else "latch"])
            and len(loads) == len(x["angles"])
            and max(map(abs, loads)) <= 6
            and loads[-1] == 0,
            "hinge-unload",
        )
    elif code == "OPEN07":
        require(
            _name(x["lid"]) and all(type(v) in (int, float) for v in x["offsets"]),
            "lid-evidence",
        )
    elif code == "OPEN08":
        angles = x["angle"]
        pivot = angles.index(min(angles))
        require(
            _name(x["cap"])
            and _signal(x["aligned"])
            and _rising(angles[pivot::-1])
            and _rising(angles[pivot:]),
            "thread-reversal",
        )
    elif code == "OPEN09":
        require(
            _name(x["film"])
            and len(x["region"]) == len(x["covered"]) == len(set(x["region"])),
            "film-coverage",
        )


_CHECKS = {
    "NAV": _navigation,
    "ID": _identity,
    "PICK": _picking,
    "DOCK": _docking,
    "OPEN": _opening,
}


def guard(code, obs):
    _CHECKS[code[:-2]](code, obs)


def improve(code, obs, params, result):
    """Fit equal acceleration/deceleration ramps in the existing NAV01 horizon."""
    if code != "NAV01":
        return result
    start, goal = obs["start"], obs["goal"]
    path = result["change"]["path"]
    n = len(path) - 1
    require(0 <= n <= 18 and path[0] == start, "route-budget")
    distance = dist(start, goal)
    if n and distance <= n * 50:
        # Symmetric weights 1, 2, ..., k, ..., k, ..., 2, 1 have
        # maximum normalized step 1/(n+1-k). Prefer the longest legal ramp.
        ramp = next(
            k for k in range((n + 1) // 2, 0, -1) if distance <= 50 * (n + 1 - k)
        )
        span = ramp * (n + 1 - ramp)
        path = [start]
        cursor = 0
        for i in range(1, n):
            cursor += min(i, n + 1 - i, ramp)
            path.append([a + (b - a) * cursor / span for a, b in zip(start, goal)])
        path.append(goal)
    require(
        all(dist(a, b) <= 50 + 1e-8 for a, b in pairwise(path))
        and dist(path[-1], goal) <= min(result["value"], 1),
        "route-budget",
    )
    return ok(dist(path[-1], goal), path=path, station=goal)
