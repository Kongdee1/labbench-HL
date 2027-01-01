"""Independent checks of the 2 ms contact traces and of the unchanged public v1 job."""

from collections import Counter, defaultdict
import numpy as np
from ..v1.audit import audit as original
from .model import DT, LIMIT, TO

SEQUENCE = ["place", "open", "close", "open", "close"]
FAULTS = {
    "normal": "ok",
    "gap": "grip",
    "offset": "interference",
    "short": "rebound",
    "shim": "obstruction",
}


def trace(op, frames):
    """Columns are documented in cell.frame. Recompute from samples, not phase-end flags."""
    errors = []

    def check(ok, label):
        if not ok:
            errors.append(label)

    n = op["steps"]
    if frames.shape != (n + 1, 32) or n <= 0 or not np.isfinite(frames).all():
        return ["samples"]
    f = frames.astype(float)
    check(np.array_equal(f[:, 0], np.arange(n + 1)), "sample_clock")
    phases = op["phases"]
    at = {name: t for t, name in phases}
    if (
        not phases
        or phases[0][0] != 0
        or len(at) != len(phases)
        or not all(0 <= i < j for i, j in zip(at.values(), list(at.values())[1:] + [n]))
    ):
        return errors + ["phase_clock"]

    def part(a, b=None):
        return slice(at[a] + 1, at.get(b, n) + 1)

    xyz = f[:, 1:4] * 1000
    xy = np.linalg.norm(xyz[:, :2] - TO, axis=1)
    tilt = np.degrees(2 * np.arcsin(np.clip(np.linalg.norm(f[:, 5:7], axis=1), 0, 1)))
    angle = np.degrees(f[:, 8])
    (
        jaw,
        keeper,
        rim,
        seat,
        tool,
        stop,
        high_jaw,
        high_keeper,
        high_rim,
        source,
        speed,
        bad,
    ) = f[:, 20:].T

    def same(key, value):
        check(op[key] is not None and abs(op[key] - value) < 2e-5, "summary_" + key)

    same("xy", xy[-1])
    same("angle", angle[-1])
    same("z", xyz[-1, 2])
    for name, values in (
        ("jaw", high_jaw),
        ("clamp", high_keeper),
        ("tool", tool),
        ("stop", stop),
        ("tilt", tilt),
    ):
        same("peak_" + name, values[1:].max())
    check(
        (f[:, 20:] >= 0).all()
        and (jaw <= high_jaw).all()
        and (keeper <= high_keeper).all()
        and (rim <= high_rim).all(),
        "force_channels",
    )
    check(np.allclose(np.linalg.norm(f[:, 4:8], axis=1), 1, atol=1e-6), "quaternion")
    why = op["reason"]
    if why != "ok":
        expected = {
            "grip": jaw[-1] <= LIMIT["grip_min_N"] and "lift" not in at,
            "interference": bool(bad[-1] and op["unexpected"]),
            "rebound": angle[-1] < LIMIT["held_deg"] and "held" in at,
            "obstruction": stop[-1] > 0.005
            and angle[-1] > LIMIT["closed_deg"]
            and tool.max() > 0.001
            and "press" in at,
        }
        check(
            expected.get(why, False)
            and not bad[:-1].any()
            and not (stop[:-1] > 0.005).any(),
            "stop_evidence",
        )
        return errors
    check(
        not bad.any()
        and not op["unexpected"]
        and high_jaw.max() <= LIMIT["jaw_N"]
        and high_keeper.max() <= LIMIT["retainer_N"]
        and tool.max() <= LIMIT["probe_N"]
        and stop.max() <= 0.005,
        "collision",
    )
    check(tilt.max() <= LIMIT["tilt_deg"] and xyz[:, 2].min() >= -0.35, "attitude")
    if op["op"] == "place":
        if list(at) != [
            "approach",
            "grasp",
            "lift",
            "carry",
            "lower",
            "seat",
            "release",
            "retract",
            "home",
            "free",
            "secure",
            "located",
        ]:
            return errors + ["placement_phases"]
        lift = part("lift", "release")
        move = part("carry", "lower")
        free = part("free", "secure")
        fixed = part("located")
        same("min_grip", jaw[lift].min())
        same("carry_z", xyz[move, 2].min())
        same("free_xy", xy[free].max())
        check(
            jaw[at["lift"]] > LIMIT["grip_min_N"]
            and jaw[lift].min() > LIMIT["grip_min_N"],
            "grip",
        )
        check(
            xyz[move, 2].min() >= LIMIT["lift_mm"]
            and not source[move].any()
            and not seat[move].any(),
            "carry",
        )
        check(np.abs(angle).max() < LIMIT["closed_deg"], "accidental_open")
        check(
            len(jaw[free]) == op["free"]
            and op["free"] * DT >= LIMIT["stable_s"]
            and not high_jaw[free].any()
            and not high_keeper[free].any()
            and seat[free].min() > 0
            and speed[free].max() <= 0.01,
            "unsupported",
        )
        check(
            len(jaw[fixed]) == op["stable"]
            and op["stable"] * DT >= LIMIT["stable_s"]
            and not high_jaw[fixed].any()
            and keeper[fixed].min() > 0
            and rim[fixed].min() > 0,
            "position",
        )
        for zone in (free, fixed):
            check(
                xy[zone].max() <= LIMIT["xy_mm"] and np.abs(xyz[zone, 2]).max() <= 0.1,
                "location",
            )
    else:
        opening = op["op"] == "open"
        action, last = ("pry", "held") if opening else ("press", "sealed")
        if list(at) != ["align", "insert", action, "unload", "withdraw", "park", last]:
            return errors + ["cap_phases"]
        held = part(last)
        touches = np.count_nonzero(tool[part(action, "unload")] > 0.001)
        check(
            touches == op["contact_ticks"] and touches > 0 and not tool[held].any(),
            "tool_contact",
        )
        check(
            keeper.min() > 0
            and xy.max() <= LIMIT["xy_mm"]
            and np.abs(xyz[:, 2]).max() <= 0.15
            and not high_jaw.any(),
            "retention",
        )
        check(
            op["stable"] == len(angle[held]) and op["stable"] * DT >= LIMIT["hold_s"],
            "hold_time",
        )
        if opening:
            same("held_min", angle[held].min())
            check(
                angle[-1] >= LIMIT["open_deg"]
                and angle[held].min() >= LIMIT["held_deg"]
                and not high_rim[held].any(),
                "rebound",
            )
        else:
            same("sealed_max", np.abs(angle[held]).max())
            same("rim_min", rim[held].min())
            check(
                np.abs(angle[held]).max() < LIMIT["closed_deg"]
                and rim[held].min() > 0
                and not stop[held].any(),
                "rim",
            )
    return errors


def series(record, tracks):
    errors = []
    prev = {}
    ops = record["operations"]
    if len(tracks) != len(ops):
        return ["missing_tracks"]
    last = 0
    order = defaultdict(list)
    for i, (op, f) in enumerate(zip(ops, tracks)):
        name = op["vessel"]
        if op["index"] != i or op["t"] < last:
            errors.append("overlap")
        last = op["t"] + op["steps"]
        if name in prev and not np.array_equal(f[0, 1:20], prev[name]):
            errors.append("discontinuity")
        prev[name] = f[-1, 1:20]
        order[name].append(op["op"])
        if order[name] != SEQUENCE[: len(order[name])]:
            errors.append("operation_order")
        errors.extend(f"{i}/{k}" for k in trace(op, f))
        if op["reason"] != "ok" and i != len(ops) - 1:
            errors.append("continued")
    if last > record["steps"]:
        errors.append("overrun")
    return errors


def probe_checks(r, tracks):
    errors = series(r, tracks)
    ops = r["operations"]
    if (
        ops[-1]["reason"] != FAULTS[r["fault"]]
        or len(ops)
        != {"normal": 5, "gap": 1, "offset": 1, "short": 2, "shim": 3}[r["fault"]]
    ):
        errors.append("fault_response")
    return errors


def audit(r, pixels, tracks):
    errors = original(r, pixels) + series(r, tracks)
    expected = []
    state = {}
    ops = r["operations"]
    for i, op in enumerate(ops):
        fields = {k: op[k] for k in ("station", "vessel", "op", "index")}
        expected.extend(
            [
                dict(event="contact_start", t=op["t"], cart=None, **fields),
                dict(
                    event="contact_end",
                    t=op["t"] + op["steps"],
                    cart=None,
                    reason=op["reason"],
                    **fields,
                ),
            ]
        )
    events = r["events"]
    if [e for e in events if e["event"].startswith("contact_")] != expected:
        return errors + ["coupling"]
    labels = {e["vessel"]: e["kind"] for e in events if e["event"] == "tube"}
    if set(labels) != set(r["fixtures"]):
        errors.append("fixture")
    active = False
    failed = []
    for e in events:
        k = e["event"]
        name = e.get("vessel")
        if k == "contact_start":
            active = True
        elif k == "contact_end":
            active = False
            op = ops[e["index"]]
            if op["kind"] != labels.get(name):
                errors.append("insert")
            if e["reason"] != "ok":
                failed.append((name, e["op"], e["reason"]))
                state[name] = "failed"
            else:
                state[name] = "open" if e["op"] == "open" else "closed"
        elif active:
            errors.append("premature_command")
        elif k == "tube":
            if state.get(name) != ("open" if e["kind"] == "ep15" else "closed"):
                errors.append("issue")
        elif k in ("aspirate", "dispense"):
            if any(state.get(x) != "open" for x in (e["src"], e["dst"]) if x in labels):
                errors.append("closed_access")
        elif k in ("pack", "sealed_rack", "lock", "start", "post_store"):
            if len(state) != 11 or set(state.values()) != {"closed"}:
                errors.append("unsafe_handoff")
        elif k in ("recap", "seal", "uncap") and name in labels:
            if state.get(name) != ("open" if k == "uncap" else "closed"):
                errors.append("permission")
    if failed != ([("P3", "close", "obstruction")] if r["scene"] == "lid" else []):
        errors.append("failure")
    if failed and events[-2]["event"] != "contact_end":
        errors.append("continued")
    if {k for k, v in state.items() if v == "closed"} != set(
        r["tally"]["sealed"]
    ).intersection(labels):
        errors.append("false_seal")
    if r["status"] == "closed" and (len(labels) != 11 or len(ops) != 55):
        errors.append("coverage")
    return errors


def compare(r, ref):
    """Retain every mismatch. A stop at the first blocked cap leaves P4 unattempted."""
    different = [
        k
        for k in (
            "order",
            "seed",
            "scene",
            "delay",
            "status",
            "seats",
            "run",
            "receipt",
            "device",
            "image_sha",
            "gel",
        )
        if r[k] != ref[k]
    ]
    for k, v in ref["tally"].items():
        if k != "sealed" and v != r["tally"][k]:
            different.append(k)

    def route(row):
        return [(m["cart"], m["load"], m["src"], m["to"]) for m in row["moves"]]

    def signature(row):
        return [
            {k: v for k, v in e.items() if k != "t"}
            for e in row["events"]
            if e["event"] in ("scan", "tube", "start", "ack")
        ]

    if route(r) != route(ref):
        different.append("route")
    if signature(r) != signature(ref):
        different.append("identity")
    a, b = (set(x["tally"]["sealed"]) for x in (ref, r))
    if b - a or a - b != ({"P4"} if r["scene"] == "lid" else set()):
        different.append("seals")
    counts = Counter(o["op"] for o in r["operations"] if o["reason"] == "ok")
    return dict(
        seed=r["seed"],
        scene=r["scene"],
        v1=ref["status"],
        v2=r["status"],
        v1_s=ref["seconds"],
        v2_s=r["seconds"],
        delta_s=round(r["seconds"] - ref["seconds"], 3),
        contact_s=round(sum(o["steps"] for o in r["operations"]) * DT, 3),
        placed=counts["place"],
        opened=counts["open"],
        closed=counts["close"],
        v1_only_sealed=" ".join(sorted(a - b)),
        v2_only_sealed=" ".join(sorted(b - a)),
        differences=" ".join(different),
        checks=" ".join(r["checks"]),
    )
