"""Preserve the public order and load rows. Replace every distinct seed for the second batch."""

from dataclasses import asdict
from itertools import product
from ..v5 import study as s
from ..v5.model import Fit, SPEC
from .model import DRIVE, AGE

DEV = 97100
KINDS = list(s.SPEC["rack"])
LOADS = s.SPEC["loads"]["pairs"]
CLASSES = ("trials", "probes", "corners", "repeat", "shift", "drive", "wear", "aging")
ORIGINAL = s.c3.load(s.START)["seed"]


def matrix(phase, v, seed):
    folder = s.HERE / "validation" / v
    jobs = s.rows(folder)
    probes = s.read_probes(folder)
    seeds = sorted({r["seed"] for r in jobs + probes})
    if phase == "public":
        swap = {i: i for i in seeds}
    elif phase in ("independent", "development"):
        swap = {k: seed + i for i, k in enumerate(seeds)}
    else:
        raise ValueError(phase)
    out = {k: [] for k in CLASSES}
    for r in jobs:
        out["trials"].append(
            dict(
                seed=swap[r["seed"]],
                scene=r["scene"],
                record=r["seed"] == jobs[0]["seed"],
            )
        )
    for r in probes:
        data = {
            key: r[key]
            for key in (
                "zone",
                "kind",
                "fault",
                "loads",
                "group",
                "fit_name",
                "delay_ms",
            )
        }
        out["probes"].append(dict(data, seed=swap[r["seed"]]))
    origin = swap[ORIGINAL]

    def case(group, k, **kw):
        x = dict(
            group=group,
            kind=k,
            seed=origin,
            loads=[13, 67],
            zone="middle",
            fault="load",
            fit_name="nominal",
            delay_ms=1,
        )
        out[group].append(dict(x, **kw))

    for signs in product((-1, 1), repeat=5):
        raw = Fit(
            *(a * b for a, b in zip(SPEC["bounds_mm"].values(), signs, strict=True))
        )
        for k, lag in product(KINDS, (1, 2)):
            case("corners", k, raw=asdict(raw), delay_ms=lag, fit_name="corner")
    for k in KINDS:
        case("repeat", k, count=24)
    if phase == "independent":
        origin = seed + 100
        for k in KINDS:
            case("aging", k, count=AGE["cycles"], accumulate=True)
            for loads in LOADS:
                for hz in DRIVE["sweep_hz"]:
                    case("drive", k, loads=loads, hz=hz)
                for depth in AGE["depths_mm"]:
                    case(
                        "wear",
                        k,
                        loads=loads,
                        wear=depth,
                        expect="wear" if depth >= AGE["reject_mm"] else "ok",
                    )
    if phase != "public":
        origin = seed + 200
        for k in KINDS:
            for sign in (-1, 1):
                for j, delta in enumerate((0.35, 0.21, 0.10, 0.5)):
                    p = [0] * 4
                    p[j] = sign * delta
                    case("shift", k, pose=p, expect="datum")
                case("shift", k, pose=[sign * 0.03, -sign * 0.015, 0, 0], expect="ok")
                case("shift", k, slip=[sign * 0.11, 0, 0, 0], expect="datum")
            for channel in ("blind", "late", "axis_loss"):
                case(
                    "shift",
                    k,
                    channel=channel,
                    expect="encoder" if channel == "axis_loss" else "datum",
                )
    tools = [(r["task"], r["shift_mm"]) for r in s.c3.load(folder / "utility.json")]
    if phase == "development":
        out["trials"] = out["trials"][:1]
        out["probes"] = [
            r
            for r in out["probes"]
            if r["seed"] == swap[probes[0]["seed"]]
            and r["zone"] == "middle"
            and r["fault"] in ("normal", "load", "miss", "jam")
        ]
        out["corners"] = []
        out["repeat"] = [dict(r, count=3) for r in out["repeat"]]
        out["shift"] = [
            r
            for r in out["shift"]
            if r["kind"] == KINDS[0]
            and r.get("channel") in ("axis_loss", "blind")
            or r.get("slip")
            or r.get("expect") == "ok"
        ]
        tools = [r for r in tools if r[1] == 0]
    return out, tools, swap[ORIGINAL]
