"""Offline checks for the v5 dry contact archives. No influence on the controller."""

import argparse
from collections import Counter
import csv
import json
from math import isclose, pi, sqrt

from experiments.pcr.v3.model import dims
from experiments.pcr.v5 import study
from experiments.pcr.v5.model import (
    HERE,
    LOCK,
    MAT,
    SPEC,
    ELASTIC,
    Fit,
    VARIANTS,
    mass_kg,
    stiffness,
    radius,
)
from experiments.pcr.v5.strength import margins
from scripts.pcr04_review import gap_screen


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def check_section(o, v, fit):
    """Recover the critical equivalent stress from the stored peak wrench."""
    fx, fy, fz, tx, ty, tz = o["wrench"]
    r = radius(v, fit)
    a = (ELASTIC["back_end"] - ELASTIC["root"]) if v == "back" else 0
    shear = sqrt(fy**2 + fz**2)
    moment = sqrt((ty + a * fz) ** 2 + (tz - a * fy) ** 2)
    normal = (abs(fx) + 4 * moment / r) / (pi * r * r)
    tangent = (2 * abs(tx) / r + 4 * shear / 3) / (pi * r * r)

    def vm(s, t):
        return MAT["stress_factor"] * sqrt(s**2 + 3 * t**2)

    expected = vm(normal, tangent)
    if v == "back":
        h, w = ELASTIC["back_up"], ELASTIC["back_width"]
        sigma = (abs(fx) + 6 * (abs(ty - h * fx) + abs(tz)) / w) / w**2
        tau = (abs(tx + h * fy) / (0.208 * w) + 1.5 * shear) / w**2
        expected = max(expected, vm(sigma, tau))
    if not isclose(o["stress_MPa"], expected, abs_tol=1e-7):
        raise ValueError("archived section load mismatch")
    if any(o[k] != value for k, value in margins(o["stress_MPa"]).items()):
        raise ValueError("margin mismatch")


def screen(items):
    values = [float(r["stress_MPa"]) for r in items]
    if not values:
        raise ValueError("missing load series")
    peak = max(values)
    flags = [margins(p) for p in values]

    def passed(r):
        return r.get("v5", r.get("reason", "ok")) == "ok" and not r.get("checks")

    return dict(
        n=len(items),
        motion=sum(map(passed, items)),
        yield_ok=sum(a["strength_ok"] for a in flags),
        fatigue_ok=sum(a["fatigue_ok"] for a in flags),
        joint=sum(
            passed(r) and a["strength_ok"] and a["fatigue_ok"]
            for r, a in zip(items, flags, strict=True)
        ),
        sensitivity_1e8=sum(
            x * MAT["min_fatigue"] <= MAT["surface_factor"] * MAT["fatigue_1e8_MPa"]
            for x in values
        ),
        peak_MPa=peak,
        worst=margins(peak),
        stress_factor_at_fatigue_limit=MAT["stress_factor"]
        * MAT["fatigue_1e7_MPa"]
        * MAT["surface_factor"]
        / (MAT["min_fatigue"] * peak)
        if peak
        else None,
        minimum_surface_factor=MAT["min_fatigue"] * peak / MAT["fatigue_1e7_MPa"],
    )


def paired_key(r):
    return tuple(r[k] for k in ("seed", "kind", "open_N", "close_N"))


def peaks(items, *fields):
    return {name: max(float(r[name] or 0) for r in items) for name in fields}


def by_variant(v):
    folder = HERE / "validation" / v
    controls = rows(folder / "probes.csv")
    jobs = rows(folder / "comparison.csv")
    actions = rows(folder / "actions.csv")
    archived = rows(HERE.parent / "v4" / "validation" / v / "probes.csv")
    previous = [r for r in rows(HERE / "v4-witness.csv") if r["variant"] == v]
    for r, q in zip(controls[: len(archived)], archived, strict=True):
        if paired_key(r) != paired_key(q) or any(
            r[k] != q[k] for k in ("group", "zone", "fault", "v4")
        ):
            raise ValueError("unpaired v4 record")
    main = [
        r
        for r in controls
        if r["group"] == "paired"
        and r["zone"] == "middle"
        and r["fault"] in ("normal", "load")
    ]
    if (
        len(main) != 30
        or len(set(map(paired_key, main))) != 30
        or list(map(paired_key, previous)) != list(map(paired_key, main))
    ):
        raise ValueError("missing witness")
    checked = 0
    sections = Counter()
    for r in [*study.rows(folder), *study.read_probes(folder)]:
        fit = Fit(**r.get("fit", {}))
        for o in r["operations"]:
            check_section(o, v, fit)
            if o["section"]:
                sections[o["section"]] += 1
            checked += 1
    utility = study.c3.load(folder / "utility.json")
    for o in utility:
        check_section(o, v, Fit())
    repeat = rows(folder / "repeat.csv")
    loops = {}
    for kind in study.SPEC["rack"]:
        z = [r for r in repeat if r["kind"] == kind]
        sequence = [r["op"] for r in z if r["reason"] == "ok"]
        loops[kind] = dict(
            complete=sequence == ["place"] + 24 * ["open", "close"] + ["return"],
            cycles=sequence.count("close"),
            residual_peak_mm=max(abs(float(r["residual_mm"])) for r in z),
            **screen([r for r in z if r["op"] in ("open", "close")]),
        )
    extra = [r for r in controls if r["group"] in ("limits", "mixed")]
    worst = max(extra, key=lambda r: float(r["stress_MPa"]))
    corners = {}
    for key in sorted({(r["fit"], r["delay_ms"]) for r in extra}):
        challenge = [r for r in extra if (r["fit"], r["delay_ms"]) == key]
        corners["/".join(key)] = dict(
            **screen(challenge),
            **peaks(
                challenge,
                "trigger_ms",
                "close_peak_N",
                "keeper_N",
                "reaction_N",
                "deflection_mm",
                "travel_mm",
            ),
        )
    closed = [r for r in jobs if r["v5"] == "closed"]
    return dict(
        mass_g=mass_kg(v) * 1000,
        stiffness_N_mm=stiffness(v),
        loads_checked=checked,
        nonzero_sections=dict(sections),
        paired_tracks=sum(int(r["matched_tracks"]) for r in previous),
        v4_conditional=screen(previous),
        v5_paired=screen(main),
        by_load={
            str(a) + "/" + str(b): {
                label: screen(
                    [
                        r
                        for r in data
                        if int(r["open_N"]) == a and int(r["close_N"]) == b
                    ]
                )
                for label, data in [("v4", previous), ("v5", main)]
            }
            for a, b in study.SPEC["loads"]["pairs"]
        },
        paired_peaks=peaks(
            main,
            "v4_deflection_mm",
            "deflection_mm",
            "v4_tool_N",
            "open_peak_N",
            "close_peak_N",
            "trigger_ms",
            "travel_mm",
        ),
        archived_outcome_changes=sum(
            r["v4"] != r["v5"] for r in controls[: len(archived)]
        ),
        loaded_jobs=screen(closed),
        work_orders=peaks(
            actions,
            "tool_N",
            "reaction_N",
            "jaw_N",
            "keeper_N",
            "deflection_mm",
            "travel_mm",
            "stress_MPa",
        ),
        historical=screen([r for r in controls if r["group"] == "fresh"]),
        extra=screen(extra),
        worst=worst,
        corners=corners,
        repeats=loops,
        tools=screen(utility),
        errors=[r for r in controls if r["checks"]],
        outages=[
            (r["fault"], r["kind"], r["op"], r["v5"], float(r["close_peak_N"]))
            for r in controls
            if r["group"] == "outage"
        ],
    )


def report():
    b = SPEC["bounds_mm"]
    clearance = {}
    for k in study.SPEC["rack"]:
        s = dims(k)[0]
        clearance[k] = {
            "side_mm": round(
                (LOCK["channel"] - LOCK["shoulder_y"]) * s
                - b["channel"]
                - b["shoulder"]
                - b["rail"],
                6,
            ),
            "capture_mm": round(
                (LOCK["shoulder_y"] - LOCK["lip_in"]) * s - b["shoulder"] - b["rail"], 6
            ),
            "vertical_after_lift_mm": round(LOCK["play"] - b["roof"] - LOCK["lift"], 6),
        }
    slots = list(gap_screen())
    for r in slots:
        r["worst_shoulder_gap_mm"] = round(r["shoulder_gap_mm"] - 2 * b["shoulder"], 6)
        r["v5_clear"] = min(r["worst_shoulder_gap_mm"], r["gap_mm"]) > 0
    return dict(
        freeze=study.c3.load(study.START)["freeze"],
        note="Dry contact only. Strength factors use a provisional bar reference. Static fit assumes aligned translation.",
        clearance=clearance,
        slots=slots,
        **{v: by_variant(v) for v in VARIANTS},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    review = report()
    study.c3.artifact(
        HERE / "mechanical-review.json",
        (json.dumps(review, indent=2, allow_nan=False) + "\n").encode(),
        args.check,
    )
    for v in VARIANTS:
        r = review[v]
        print(
            v,
            r["paired_tracks"],
            r["v4_conditional"]["joint"],
            r["v5_paired"]["joint"],
            r["extra"],
        )
