"""Recompute the dry acceptance checks from sampled contacts and the v1 clock."""

from collections import defaultdict
import numpy as np
from ..v1.audit import audit as base_audit
from .model import DT, LIMIT, TRAVEL, PARK, Y, HEAD, DOCK, SPEC, dims

ORDER = ("place", "open", "close", "open", "close", "return")
FAULTS = {
    "gap": "grip",
    "miss": "no_contact",
    "shim": "obstruction",
    "jam": "interference",
    "tight": "interference",
    "narrow": "interference",
    "offset": "interference",
    "short": "rebound",
}


def survey():
    """Conservative axis-aligned gaps along the vertical rack approach, in mm."""
    for k, rack in SPEC["rack"].items():
        s = dims(k)[0]
        for layout in ("pitch", "tight", "narrow"):
            dx, dy = rack[layout]
            for i in range(rack["rows"]):
                for j in range(rack["columns"]):
                    # Both sides see the same envelope wherever a neighbour exists.
                    gaps = {}
                    for side, col in (("left", j - 1), ("right", j + 1)):
                        if 0 <= col < rack["columns"]:
                            gaps[side] = dx - 14.4 * s - 1.02 - HEAD["finger_thickness"]
                    if i > 0:
                        gaps["back"] = dy - 16.2 * s
                    if i < rack["rows"] - 1:
                        gaps["front"] = dy - 16.2 * s
                    gaps["nose_height"] = (
                        HEAD["nose_z"]
                        - HEAD["nose_radius"]
                        + (DOCK["datum"] - 1) * s
                        - 0.16
                    )
                    worst = min(gaps, key=gaps.get)
                    yield dict(
                        kind=k,
                        layout=layout,
                        row=i,
                        col=j,
                        dx=dx,
                        dy=dy,
                        tightest=worst,
                        gap_mm=round(gaps[worst], 5),
                        clear=min(gaps.values()) > 0,
                    )


def trace(o, f):
    errors = []

    def check(ok, msg):
        if not ok:
            errors.append(msg)

    if f.shape != (o["steps"] + 1, 25) or not np.isfinite(f).all():
        return ["samples"]
    f = f.astype(float)
    check(np.array_equal(f[:, 0], np.arange(len(f))), "ticks")
    check(not (f[:, 16:23] < 0).any(), "negative_force")
    check(np.allclose(np.linalg.norm(f[:, 5:9], axis=1), 1), "orientation")
    angle = np.degrees(f[:, 9])
    z = f[:, 4] * 1000
    tilt = np.degrees(2 * np.arcsin(np.clip(np.linalg.norm(f[:, 6:8], axis=1), 0, 1)))
    check(
        abs(o["angle"] - angle[-1]) < 2e-5 and o["tool_N"] + 2e-5 >= f[1:, 21].max(),
        "readout",
    )
    phases = {name: start for start, name in o["phases"]}
    if (
        not phases
        or next(iter(phases.values())) != 0
        or len(set(phases.values())) != len(o["phases"])
        or list(phases.values()) != sorted(phases.values())
    ):
        return ["phases"]

    def part(a, b=None):
        return slice(phases[a] + 1, phases.get(b, len(f) - 1) + 1)

    if o["reason"] != "ok":
        why = o["reason"]
        if why == "grip":
            check(f[-1, 16] <= LIMIT["grip"], "grip_stop")
        if why == "interference":
            check(bool(o["unexpected"]), "pair")
        if why == "obstruction":
            check(o["pin_N"] > 0.005 and abs(angle[-1]) >= 1 and not f[-1, 23], "stop")
        if why == "no_contact":
            check(not f[:, 21].any(), "miss")
        if why == "rebound":
            check(angle[-1] < LIMIT["held"], "rebound")
        if why == "retention":
            check(
                o["reaction_N"] > DOCK["max_reaction"]
                or abs(z[-1]) > 0.15
                or np.linalg.norm(f[-1, 2:4] * 1000 - [0, Y]) > LIMIT["xy"],
                "fixture_stop",
            )
        if why == "unseated":
            check(not f[-1, 23] or abs(angle[-1]) >= 1 or not f[-1, 20], "false_stop")
        return errors
    check(
        o["unexpected"] is None
        and tilt.max() <= LIMIT["tilt"]
        and o["tilt_deg"] <= LIMIT["tilt"]
        and not f[:, 22].any(),
        "interference",
    )
    check(
        o["jaw_N"] <= HEAD["jaw_stop"]
        and o["tool_N"] <= HEAD["nose_stop"]
        and o["reaction_N"] <= DOCK["max_reaction"],
        "load",
    )
    check(np.max(np.abs(f[-1, 11:16] * 1000 - (*PARK, PARK[-1]))) < 0.06, "park")
    op = o["op"]
    target = 0 if op == "return" else Y
    xy = np.linalg.norm(f[:, 2:4] * 1000 - [0, target], axis=1)
    if op in ("place", "return"):
        a = op == "place"
        move = "insert_sleeve" if a else "extract_sleeve"
        if (
            not {
                "sleeve_rest",
                move,
                "handle_release",
                "lift",
                "release",
                "carry",
                "lower",
                "free",
                "seat",
            }
            <= phases.keys()
        ):
            return ["sequence"]
        check((phases["sleeve_rest"] < phases["lift"]) == a, "unload_order")
        transfer = part(move, "handle_release")
        rest = part("sleeve_rest", "clear" if a else "home")
        check(
            (f[transfer, 17] > 0.02).all()
            and not f[rest, 17].any()
            and len(f[rest]) * DT >= LIMIT["rest_s"],
            "handle",
        )
        check(
            abs(f[0, 1] * 1000 - (TRAVEL if a else 0)) < LIMIT["xy"]
            and np.max(np.abs(f[rest, 1] * 1000 - (0 if a else TRAVEL))) <= LIMIT["xy"],
            "cassette",
        )
        check(
            not f[:, 24].any() and np.abs(angle).max() < 1 and f[:, 23].all(),
            "free_body",
        )
        check(
            f[part("lift", "release"), 16].min() > LIMIT["grip"]
            and o["weak_N"] > LIMIT["grip"],
            "grip",
        )
        cross = part("carry", "lower")
        check(z[cross].min() >= LIMIT["lift"] and not f[cross, 18:20].any(), "lift")
        seat = part("free", "home" if a else "handle_align")
        check(
            len(f[seat]) * DT >= LIMIT["rest_s"]
            and not f[seat, 16].any()
            and f[seat, 19 if a else 18].min() > 0
            and xy[seat].max() <= LIMIT["xy"]
            and np.abs(z[seat]).max() <= 0.12,
            "release",
        )
    else:
        opening = op == "open"
        final = "held" if opening else "sealed"
        if final not in phases:
            return ["missing_hold"]
        hold = part(final)
        check(
            f[:, 24].all() and xy.max() <= LIMIT["xy"] and not f[:, 16:18].any(),
            "hold_down",
        )
        check(
            f[:, 21].max() > 0.001
            and o["snap"]
            and o["snap_N"]
            and len(np.flatnonzero(np.diff(f[:, 23]))) == 1
            and abs(f[o["snap"], 23] - int(not opening)) < 0.01,
            "snap",
        )
        check(len(f[hold]) * DT >= LIMIT["hold_s"] and not f[hold, 21].any(), "unload")
        if opening:
            check(
                angle[hold].min() >= LIMIT["held"]
                and angle[-1] >= LIMIT["opening"]
                and not f[hold, 20].any(),
                "open",
            )
        else:
            check(np.abs(angle[hold]).max() < 1 and f[hold, 20].min() > 0, "seal")
    return errors


def series(r, tracks):
    errors = []
    order = defaultdict(list)
    prev = {}
    end = 0
    for i, (o, f) in enumerate(zip(r["operations"], tracks, strict=True)):
        name = o["vessel"]
        if o["index"] != i or o["t"] < end:
            errors.append("overlap")
        end = o["t"] + o["steps"]
        if name in prev and not np.array_equal(prev[name], f[0, 1:16]):
            errors.append("discontinuity")
        prev[name] = f[-1, 1:16]
        order[name].append(o["op"])
        if tuple(order[name]) != ORDER[: len(order[name])]:
            errors.append("order")
        if o["reason"] != "ok" and i + 1 != len(tracks):
            errors.append("continued")
        errors.extend(f"{i}/{e}" for e in trace(o, f))
    if end > r["steps"]:
        errors.append("clock")
    return errors


def audit(r, pixels, tracks):
    errors = base_audit(r, pixels) + series(r, tracks)
    ops = r["operations"]
    events = r["events"]
    stamps = [e for e in events if e["event"] in ("contact_start", "contact_end")]
    if len(stamps) != len(ops) * 2:
        return errors + ["stamp_count"]
    for i, o in enumerate(ops):
        a, b = stamps[2 * i : 2 * i + 2]
        if not (
            a["event"] == "contact_start"
            and b["event"] == "contact_end"
            and a["t"] == o["t"]
            and b["t"] == o["t"] + o["steps"]
            and b["reason"] == o["reason"]
            and all(a[k] == b[k] == o[k] for k in ("index", "op", "vessel", "station"))
        ):
            errors.append("coupling")
    state = {}
    for e in events:
        k = e["event"]
        if k == "contact_end":
            state[e["vessel"]] = e["op"] if e["reason"] == "ok" else "failed"
        elif k in ("aspirate", "dispense"):
            if any(
                state.get(x) != "open"
                for x in (e["src"], e["dst"])
                if x in r["fixtures"]
            ):
                errors.append("closed_access")
        elif k in ("pack", "sealed_rack", "start", "lock"):
            if len(state) != 11 or not set(state.values()) <= {
                "place",
                "close",
                "return",
            }:
                errors.append("early_handoff")
        elif k == "post_store" and list(state.values()).count("return") != 11:
            errors.append("missing_recovery")
    if {k for k, v in state.items() if v in {"place", "close", "return"}} != set(
        r["tally"]["sealed"]
    ).intersection(state):
        errors.append("false_close")
    if r["status"] == "closed" and len(ops) != 66:
        errors.append("coverage")
    failures = [(o["vessel"], o["reason"]) for o in ops if o["reason"] != "ok"]
    if failures != ([("P3", "obstruction")] if r["scene"] == "lid" else []):
        errors.append("unexpected_stop")
    return errors


def compare(r, v):
    bad = [
        k
        for k in (
            "seed",
            "scene",
            "order",
            "status",
            "device",
            "receipt",
            "run",
            "delay",
            "seats",
            "image_sha",
            "gel",
            "tally",
        )
        if r[k] != v[k]
    ]

    def route(r):
        return [(m["cart"], m["load"], m["src"], m["to"]) for m in r["moves"]]

    def labels(r):
        return [
            {k: v for k, v in e.items() if k != "t"}
            for e in r["events"]
            if e["event"] in ("tube", "start", "scan", "ack")
        ]

    if route(r) != route(v):
        bad.append("route")
    if labels(r) != labels(v):
        bad.append("identity")

    def seq(row):
        return [
            (o["vessel"], o["station"], o["op"], o["reason"])
            for o in row["operations"]
            if o["op"] != "return"
        ]

    if seq(r) != seq(v):
        bad.append("actions")
    return dict(
        seed=r["seed"],
        scene=r["scene"],
        v2=v["status"],
        v3=r["status"],
        v2_s=v["seconds"],
        v3_s=r["seconds"],
        delta_s=round(r["seconds"] - v["seconds"], 3),
        actions=len(r["operations"]),
        returns=sum(o["op"] == "return" for o in r["operations"]),
        differences=" ".join(bad),
        checks=" ".join(r["checks"]),
    )
