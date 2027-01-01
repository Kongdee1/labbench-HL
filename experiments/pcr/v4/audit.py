"""Preserve v3's 25 channels and thresholds. Audit additional physical evidence separately."""

import numpy as np
from ..v3 import audit as prior
from ..v3.model import DOCK, LIMIT, SUB, Y, dims
from .model import LEVER, LOCK


def check(r, tracks, pixels=None):
    ops = r["operations"]
    if len(ops) != len(tracks) or any(
        f.shape != (o["steps"] + 1, 32) or not np.isfinite(f).all()
        for o, f in zip(ops, tracks)
    ):
        return ["samples"]
    # Column 24 certifies hold-down during a cap operation. The full-time overlap is 31.
    base = [f[:, :25] for f in tracks]
    errors = prior.audit(r, pixels, base) if "scene" in r else prior.series(r, base)
    prev = {}
    for o, f in zip(ops, tracks, strict=True):
        s = dims(o["kind"])[0]
        name = o["vessel"]
        if name in prev and not np.array_equal(prev[name], f[0, 25:]):
            errors.append("flex_discontinuity")
        prev[name] = f[-1, 25:]
        if o["integrations"] < SUB * o["steps"]:
            errors.append("rate")
        if not np.allclose(
            LEVER * np.linalg.norm(np.sin(f[:, 25:27]), axis=1), f[:, 30], atol=2e-6
        ):
            errors.append("flex")
        for field, col in (
            ("reaction_N", 29),
            ("keeper_N", 27),
            ("keeper_N", 28),
            ("deflection_mm", 30),
        ):
            if f[1:, col].max() > o[field] + 5e-6:
                errors.append(field)
        if o["reason"] != "ok":
            continue
        x = (f[:, 2] - f[:, 1]) * 1000
        overlap = (
            (np.abs(x) < LIMIT["xy"])
            & (np.abs(f[:, 3] * 1000 - Y) < (LOCK["shoulder_y"] - LOCK["lip_in"]) * s)
            & (np.abs(f[:, 4] * 1000) < 0.15)
        )
        if not np.array_equal(overlap, f[:, 31].astype(bool)):
            errors.append("geometry")
        if max(o["keeper_N"], o["reaction_N"]) > DOCK["max_reaction"]:
            errors.append("fixture_force")
        op = o["op"]
        phases = {k: i for i, k in o["phases"]}
        if op in ("place", "return"):
            load = op == "place"
            phase = "capture" if load else "unlock"
            end = "seat" if load else "lift"
            if not (0 <= phases.get(phase, -1) < phases[end]):
                errors.append("slide")
                continue
            i, j = phases[phase], phases[end]
            if (
                x[i if load else j] > -(LOCK["rail_half"] + 7.2) * s
                or not overlap[j if load else i]
                or f[i + 1 : j + 1, 16].min() <= LIMIT["grip"]
                or overlap[-1] != load
            ):
                errors.append("slide")
        else:
            if not overlap.all() or not f[:, 31].all():
                errors.append("capture")
            if op == "open" and (o["keeper_N"] <= 0.02 or f[:, 27:29].max() <= 0.02):
                errors.append("no_proof")
            if o["deflection_mm"] <= 0.0001 or f[-1, 30] > 0.001:
                errors.append("elastic")
    if "scene" not in r:
        fault = r["fault"]
        last = ops[-1]
        expected = prior.FAULTS.get(fault, "unlocked" if fault == "unlocked" else "ok")
        if last["reason"] != expected or (expected == "ok" and last["op"] != "return"):
            errors.append("diagnosis")
        part = dict(
            tight="neighbor_", narrow="neighbor_", jam="railStop", offset="socket"
        ).get(fault)
        if part and part not in (last["unexpected"] or ""):
            errors.append("pair")
    return errors
