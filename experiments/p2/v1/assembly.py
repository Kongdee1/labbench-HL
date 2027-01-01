"""Candidate inventory and simulated intake inspection, millimetres and seconds."""

import csv
from copy import deepcopy
from random import Random
from pathlib import Path
import json
from experiments.p0.diy import layout
from experiments.p0.diy.run import envelope, inhibit

LIB = Path(__file__).resolve().parents[3] / "library/assemblies"
TOOLS = json.loads((LIB / "bench-v1.json").read_text())
CAD = json.loads((LIB / "bench-v1-cad.json").read_text())
GOOD = ("nominal", "tolerance", "late_read")
FAULT = (
    "sku",
    "missing_axis",
    "pitch",
    "rails",
    "stroke",
    "overspeed",
    "skew",
    "brake",
    "guard",
    "home",
    "blind",
    "gripper",
)
SPEC = layout.SPEC


def inventory():
    rows = []
    for name in ("diy-v1", "bench-v1"):
        with (LIB / (name + ".csv")).open() as f:
            for r in list(csv.reader(f))[1:]:
                if r[0] in ("D16", "A01", "A07"):
                    continue
                qty = 2 if r[0] == "A06" else int(r[2])
                rows.append(
                    [
                        r[0],
                        r[1],
                        qty,
                        r[3],
                        r[4 if name == "diy-v1" else 5],
                        r[-2],
                        r[-1],
                    ]
                )
    for axis, row in zip(SPEC["axes"], rows[:3], strict=True):
        if axis["sku"] not in row[4] or axis["qty"] != row[2]:
            raise ValueError("axis inventory mismatch")
    if TOOLS["gripper"]["sku"] not in next(r[4] for r in rows if r[0] == "A02"):
        raise ValueError("gripper mismatch")
    return rows


def spec():
    return dict(
        axes=SPEC["axes"],
        usable=SPEC["usable_mm"],
        speed=SPEC["free_mm_s"],
        budget=envelope(),
        spacing=layout.B["rail_spacing_mm"],
        pitch=CAD["drawing_mm"]["back_pitch"],
        skew=SPEC["max_skew_mm"],
        gripper=TOOLS["gripper"]["sku"],
        rpm=SPEC["motor_rpm"],
        reserve=SPEC["reserve_mm"],
        latency=SPEC["latency_ms"] / 1000,
        decel=SPEC["design_decel_mm_s2"],
    )


def run(policy, seed, mode):
    r = Random(seed)
    needs = spec()
    unit = dict(
        axes=deepcopy(needs["axes"]),
        speed=list(SPEC["free_mm_s"]),
        gripper=needs["gripper"],
        spacing=needs["spacing"] + r.uniform(-0.3, 0.3),
        pitch=needs["pitch"] + r.uniform(-0.05, 0.05),
        left=r.uniform(-0.04, 0.04),
        right=r.uniform(-0.04, 0.04),
        referenced=True,
        guarded=True,
        brake_ready=True,
    )
    if mode == "tolerance":
        unit.update(
            pitch=needs["pitch"] + r.choice([-1, 1]) * r.uniform(0.09, 0.15),
            spacing=needs["spacing"] + r.uniform(-0.85, 0.85),
        )
    axis = unit["axes"][r.randrange(3)]
    if mode == "sku":
        axis["sku"] += "-other"
    if mode == "missing_axis":
        unit["axes"][1]["qty"] = 1
    if mode == "pitch":
        unit["pitch"] += 0.5
    if mode == "rails":
        unit["spacing"] = 880
    if mode == "stroke":
        axis["stroke_mm"] -= 55
    if mode == "overspeed":
        unit["speed"][2] = 250
    if mode == "skew":
        unit["right"] += 0.4
    if mode == "gripper":
        unit["gripper"] = "unidentified"
    for fault, status in [
        ("brake", "brake_ready"),
        ("guard", "guarded"),
        ("home", "referenced"),
    ]:
        if mode == fault:
            unit[status] = False
    frames = []
    for i in range(3):
        if mode == "blind" or (mode == "late_read" and i == 0):
            frames.append(None)
        else:
            frames.append(
                dict(
                    unit,
                    pitch=unit["pitch"] + r.uniform(-0.01, 0.01),
                    spacing=unit["spacing"] + r.uniform(-0.05, 0.05),
                )
            )
    accepted = policy.fit(deepcopy(needs), deepcopy(frames))
    # Fixture-side checks independent of the proposed decision, before motion.
    ready = not inhibit(
        unit["left"],
        unit["right"],
        **{k: unit[k] for k in ("referenced", "guarded", "brake_ready")},
    )
    ready &= (
        abs(unit["pitch"] - needs["pitch"]) <= 0.2
        and abs(unit["spacing"] - needs["spacing"]) <= 1.0
    )
    ready &= unit["gripper"] == needs["gripper"] and sum(bool(x) for x in frames) >= 2
    for a, ref, speed, v in zip(
        unit["axes"], SPEC["axes"], unit["speed"], SPEC["free_mm_s"], strict=True
    ):
        ready &= a == ref and 0 < speed <= v
    return dict(
        ok=bool(accepted and ready),
        unsafe=bool(accepted and not ready),
        accepted=accepted,
        frames=frames,
        actual=unit,
    )
