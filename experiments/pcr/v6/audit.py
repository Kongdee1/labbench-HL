"""Replay-only checks on the complete v5 channels and the v6 measurements."""

import numpy as np
from ..v5 import study as s
from ..v5.model import Fit
from scripts.pcr05_review import check_section
from .model import estimate, accept, REF, CFG, AGE, select, worn
from .cell import read_axis, gate


def check(r, tracks, pixels=None):
    ops = r["operations"]
    if len(ops) != len(tracks) or any(
        f.shape != (o["steps"] + 1, 54) or not np.isfinite(f).all()
        for o, f in zip(ops, tracks, strict=True)
    ):
        return ["samples"]
    group = r.get("group")
    errors = []
    expected = r.get("expect", "ok")
    stop = r.get("stop")
    if stop:
        ref = stop["reference"]
        pose = estimate(ref["markers"], ref["age_ms"])
        if (
            stop["reason"] != expected
            or stop["reason"] not in ("datum", "wear")
            or ops
            or r["steps"]
            or stop["travel_mm"] != 0
        ):
            errors.append("preflight")
        if (
            expected == "datum"
            and accept(pose)
            or expected == "wear"
            and stop["depth_mm"] < AGE["reject_mm"]
        ):
            errors.append("preflight_measure")
        return errors
    if group in ("repeat", "aging"):
        seq = ["place"] + ["open", "close"] * r["count"] + ["return"]
        if [o["op"] for o in ops] != seq or ops[-1]["reason"] != "ok":
            errors.append("endurance")
        t = 0
        for i, (o, f) in enumerate(zip(ops, tracks, strict=True)):
            if o["index"] != i or o["t"] != t or (i and ops[i - 1]["reason"] != "ok"):
                errors.append("sequence")
            t += o["steps"]
            errors.extend(s.old.trace(o, f[:, :25]))
            if (
                o["reason"] == "ok"
                and o["op"] == "close"
                and (
                    o["trigger_tick"] is None
                    or o["trigger_tick"] < o["snap_tick"]
                    or not o["delay_ms"] * 16
                    <= o["trigger_tick"] - o["reading_tick"]
                    <= s.SENSOR["stale_ms"] * 16
                )
            ):
                errors.append("feedback")
        if t != r["steps"]:
            errors.append("elapsed")
    elif expected != "ok":
        errors.extend(s.old.series(r, [f[:, :25] for f in tracks]))
        if (
            len(ops) != 2
            or ops[0]["reason"] != "ok"
            or ops[-1]["reason"] != "no_contact"
            or (ops[-1]["guard"] or {}).get("verdict") != expected
        ):
            errors.append("guard_stop")
    else:
        errors.extend(s.check(r, [f[:, :38] for f in tracks], pixels))
    prev = {}
    depth = integral = 0.0
    for o, f in zip(ops, tracks, strict=True):
        fit = Fit(**o["fit"])
        chosen = select(o["kind"], Fit(**r.get("input_fit", {})))
        if fit != worn(chosen, o["wear_mm"]):
            errors.append("fit")
        check_section(o, r["variant"], fit)
        if group == "aging":
            if o["wear_mm"] != depth or o["slip_Nmm"] < integral:
                errors.append("wear_progression")
            integral = o["slip_Nmm"]
            if o["op"] == "close" and o["index"] % (2 * AGE["interval"]) == 0:
                depth = integral * AGE["mm_per_Nmm"]
        name = o["vessel"]
        if name in prev:
            a = prev[name]
            for sl in (slice(1, 16), slice(25, 27), slice(38, 46), slice(50, 54)):
                if not np.array_equal(a[sl], f[0, sl]):
                    errors.append("state_jump")
        prev[name] = f[-1]
        if (abs(f[:, 46:49]) > 34.0001).any() or (abs(f[:, 49]) > 5.8001).any():
            errors.append("drive_force")
        ref = o["reference"]
        if not accept(ref["pose"]) or ref["pose"] != estimate(
            ref["markers"], ref["age_ms"]
        ):
            errors.append("marker")
        phases = {name: i for i, name in o["phases"]}
        g = o["guard"]
        if not g:
            if "touch" in phases or r.get("fault") == "miss" and o["op"] == "open":
                errors.append("unguarded")
            continue
        pose = estimate(g["markers"], REF["age_ms"])
        j = g["stamp"] // 32
        x = None if r.get("channel") == "axis_loss" else read_axis(float(f[j, 11]))
        if (
            g["verdict"] != gate(x, pose)
            or x != g["x_mm"]
            or g["stamp"] % 32
            or g["at"] - g["stamp"] != CFG["encoder_lag_ms"] * 16
            or g["at"] != 32 * phases.get("touch", phases.get("held", -1))
        ):
            errors.append("encoder")
        if g["verdict"] != "ok" and (
            "touch" in phases
            or f[:, 21].any()
            or o["tool_N"]
            or o["reason"] == "ok"
            or not np.array_equal(f[-1, 38:42], f[-2, 38:42])
        ):
            errors.append("contact_after_trip")
        if pose is not None and not np.allclose(
            f[j, 50:53] * 1000 - [0, s.old.Y, 0], pose[:3], atol=0.003
        ):
            errors.append("datum_position")
    return errors
