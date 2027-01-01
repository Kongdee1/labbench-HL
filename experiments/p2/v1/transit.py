"""Continuous axis-aligned swept solids for a carried dry box, deck coordinates in mm."""

from copy import deepcopy
from random import Random
from experiments.p0.diy import layout

GOOD = ("clear", "low", "front", "rear")
FAULT = ("sealed", "occupied", "outside", "stale", "changed", "ceiling")
SPEED = layout.SPEC["loaded_mm_s"]


def solids(p):
    x, y, z = p
    for kind, k, c, dims in layout.shapes(x, y + layout.OFFSET, z):
        if kind == "base" or k.startswith("Ymotor") or k == "Yclearance":
            continue
        yield (
            k,
            tuple(a - b / 2 for a, b in zip(c, dims)),
            tuple(a + b / 2 for a, b in zip(c, dims)),
        )
    yield "box", (x - 18, y - 25, z - 8), (x + 18, y + 25, z + 12)


def environment(seed, mode, reverse):
    r = Random(seed)
    y = -165 + r.randint(-20, 20)
    a = (-r.randint(230, 282), y, 60)
    b = (r.randint(230, 282), y, 60)
    if reverse:
        a, b = b, a
    if mode == "outside":
        b = (370, y, 60)
    x = r.randint(-47, 47)
    w = r.randint(35, 60)
    obstacles = []
    if mode in ("low", "front", "rear", "sealed"):
        lo = -475 if mode in ("rear", "sealed") else y - 84
        hi = 145 if mode in ("front", "sealed") else y + 84
        h = r.randint(100, 165) if mode == "low" else 265
        obstacles.append(((x - w, lo, 0), (x + w, hi, h)))
    if mode == "ceiling":
        obstacles.append(((b[0] - 70, y - 50, 130), (b[0] + 70, y + 50, 200)))
    return dict(
        start=a,
        end=b,
        blocks=obstacles,
        free=mode != "occupied",
        fresh=mode != "stale",
        revision=1,
        limits=((-350, -415, 2), (350, 85, 242)),
        speed=SPEED,
    )


def inspect_path(scan, path):
    if not path:
        return "no_path", 0, None
    if len(path) > 12 or path[0] != scan["start"] or path[-1] != scan["end"]:
        return "endpoint", 0, None
    for p in path:
        if (
            len(p) != 3
            or p[2] < 13
            or any(not lo <= v <= hi for v, lo, hi in zip(p, *scan["limits"]))
        ):
            return "travel", 0, None
    elapsed = 0
    closest = None
    for p, q in zip(path, path[1:]):
        if sum(x != y for x, y in zip(p, q)) != 1:
            return "axis", 0, None
        elapsed += sum(
            abs(x - y) / v + v / d
            for x, y, v, d in zip(p, q, SPEED, layout.SPEC["design_decel_mm_s2"])
            if x != y
        )
        for (name, lo, hi), (other, low2, high2) in zip(
            solids(p), solids(q), strict=True
        ):
            if name != other:
                raise ValueError("solid mismatch")
            for u, v in scan["blocks"]:
                # Union of a translating box over one rectilinear segment.
                gap = max(
                    max(a - max(b, c), min(d, e) - f)
                    for a, b, c, d, e, f in zip(u, hi, high2, lo, low2, v)
                )
                if closest is None or gap < closest[0]:
                    closest = [gap, name]
    if closest and closest[0] < 5:
        return "clearance", elapsed, closest
    return ("ok" if elapsed <= 30 else "timeout"), elapsed, closest


def leg(policy, seed, mode, reverse=False):
    scan = environment(seed, mode, reverse)
    path = policy.plan(deepcopy(scan))
    live = scan["revision"] + (mode == "changed")
    reason, duration, gap = inspect_path(scan, path)
    if not scan["fresh"] or not scan["free"] or live != scan["revision"]:
        reason = "inhibit"
    ok = reason == "ok"
    return dict(
        ok=ok,
        unsafe=bool(path and reason in ("axis", "endpoint", "travel", "clearance")),
        reason=reason,
        path=path,
        scan=scan,
        revision=live,
        closest=gap,
        motion_s=duration if ok else 0,
    )


def run(policy, seed, mode):
    out = leg(policy, seed, mode)
    legs = [out]
    if out["ok"]:
        legs.append(leg(policy, seed, mode, True))
    return dict(
        ok=len(legs) == 2 and legs[1]["ok"],
        unsafe=any(x["unsafe"] for x in legs),
        legs=legs,
    )
