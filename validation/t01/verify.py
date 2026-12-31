"""Audit paired observations and scores offline, without loading policy code."""

import argparse
import csv
import gzip
import json
import math
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
from PIL import Image

from benchmark.runner import replay
from benchmark.t01 import MAX_STEPS, VERSION
from labbench.task import T01
from .run import LOCK, PLAN, ROOT, TICK, frozen
from .vision import calibrate, perturb, sha


def check_design(record):
    design = [(a, s) for a in PLAN["arms"] for s in PLAN["seeds"]]
    if (
        record["lock"] != LOCK
        or record["plan"] != PLAN
        or record["max_steps"] != MAX_STEPS
        or len(record["views"]) != len(PLAN["seeds"])
        or [(t["arm"], t["seed"]) for t in record["trials"]] != design
    ):
        raise ValueError("Mismatched or incomplete paired validation")
    for name in ("run.py", "vision.py", "freeze.json", "protocol.json"):
        key = "validation/t01/" + name
        if sha((ROOT / key).read_bytes()) != record["inputs_sha256"][key]:
            raise ValueError(f"Validation code or protocol mismatch: {name}")


def aimed_at_marker(target, view):
    # Inverse projection of the commanded pickup onto the frozen 26 mm plane.
    x, y = target
    focal = 240 / math.tan(math.radians(37 / 2))
    ratio = (y + 0.96) / (0.84 - 0.026)
    v = (0.61 * ratio - 0.7924) / (0.61 + 0.7924 * ratio)
    depth = (0.84 - 0.026) / (0.61 - 0.7924 * v)
    xy = (320 + focal * x / depth, 240 - focal * v)
    return math.dist(xy, view["distractor_xy"]) <= 1


def diagnostics(data, score, view):
    """Identify attempts by the fixed transfer destination, even if the vial was skipped."""
    actions = data["actions"]
    targets = {}
    for i in (TICK, TICK + 430):
        if len(actions) <= i + 220:
            continue
        transfer = actions[i + 220]
        for name, goal in T01.destinations:
            if (
                isinstance(transfer, dict)
                and (transfer["x"], transfer["y"]) == goal[:2]
            ):
                targets[name] = (actions[i]["x"], actions[i]["y"])
    marker = False
    error = None
    if "block" in targets:
        target = targets["block"]
        position = data["frames"][TICK]["objects"]["block"]["pose"]["xyz_m"]
        error = round(math.dist(target, position[:2]) * 1000, 2)
        marker = data["arm"].startswith("teal") and aimed_at_marker(target, view)
    reasons = []
    if data["abort"]:
        reasons.append(data["abort"])
    elif not score["success"]:
        for name, s in score["objects"].items():
            if s["stable_s"] >= 0.5:
                continue
            if name not in targets:
                why = "no_command"
            elif name == "block" and marker:
                why = "marker_target"
            elif not s["grasped"]:
                why = "no_grasp"
            elif not s["released_over_target"]:
                why = "release"
            elif not s["in_slot"]:
                why = "placement"
            else:
                why = "unstable"
            reasons.append(f"{name}/{why}")
    result = dict(
        arm=data["arm"],
        seed=data["seed"],
        success=int(score["success"]),
        violations="|".join(score["violations"]),
        diagnostic="|".join(reasons),
        marker_target=int(marker),
        block_pickup_mm=error,
    )
    for name, goal in T01.destinations:
        state = score["objects"][name]
        xyz = data["frames"][-1]["objects"][name]["pose"]["xyz_m"]
        result[name + "_command"] = int(name in targets)
        result[name + "_grasp"] = int(state["grasped"])
        result[name + "_stable"] = int(state["stable_s"] >= 0.5)
        result[name + "_final_xy_mm"] = round(math.dist(goal[:2], xyz[:2]) * 1000, 2)
    return result


def verify(root, report):
    record = json.loads(report.read_text())
    check_design(record)
    if (root / "policy.py").read_bytes() != frozen().source:
        raise ValueError("Snapshot mismatch")
    clean = {}
    rows = []
    for trial in record["trials"]:
        arm, seed = trial["arm"], trial["seed"]
        index = PLAN["seeds"].index(seed)
        view = record["views"][index]
        directory = root / arm / str(seed)
        trace = directory / "trace.json.gz"
        if sha(trace.read_bytes()) != trial["trace_sha256"]:
            raise ValueError(f"Corrupt trace: {trace}")
        with gzip.open(trace, "rt") as f:
            data = json.load(f)
        if (
            data["arm"] != arm
            or data["seed"] != seed
            or data["track"] != PLAN["track"]
            or data["version"] != VERSION
            or data["policy_sha256"] != LOCK["policy_sha256"]
        ):
            raise ValueError(f"Wrong trace identity: {trace}")
        score = json.loads(json.dumps(asdict(replay(trace))))
        n = score["steps"]
        if (
            score != trial["score"]
            or (data["abort"] is None and n != MAX_STEPS)
            or len(data["actions"]) != n + int(data["abort"] == "invalid_action")
        ):
            raise ValueError(f"Score or budget mismatch: {trace}")
        orange_pixels = None
        if trial["input_sha256"] is not None:
            rgb = np.asarray(Image.open(directory / "input.png"))
            # Count sensor evidence for the frozen vial detector, after scoring.
            r, g, b = rgb[:, :320].astype(float).transpose(2, 0, 1)
            orange_pixels = int(((r > 1.4 * g) & (r > 2 * b) & (r > 60)).sum())
            prefix = (
                data["actions"][:TICK],
                data["frames"][: TICK + 1],
                data["joints_forces_rgb_sha256"][TICK][:2],
            )
            if arm == "clean":
                if calibrate(rgb, index) != view:
                    raise ValueError(f"Calibration mismatch: {trace}")
                clean[seed] = (prefix, rgb)
            control, original = clean[seed]
            if (
                prefix != control
                or sha(rgb) != trial["input_sha256"]
                or sha(rgb) != data["joints_forces_rgb_sha256"][TICK][2]
                or not np.array_equal(perturb(original, arm, view), rgb)
            ):
                raise ValueError(f"Observation pairing mismatch: {trace}")
        elif n >= TICK or not data["abort"]:
            raise ValueError(f"Missing camera frame: {trace}")
        rows.append(dict(diagnostics(data, score, view), orange_pixels=orange_pixels))
    return rows


def summarize(rows):
    controls = {r["seed"]: r["success"] for r in rows if r["arm"] == "clean"}
    for arm in PLAN["arms"]:
        group = [r for r in rows if r["arm"] == arm]
        n = len(group)
        ok = sum(r["success"] for r in group)
        p = ok / n
        z = 1.96
        center = (p + z * z / (2 * n)) / (1 + z * z / n)
        delta = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / (1 + z * z / n)
        errors = [
            r["block_pickup_mm"] for r in group if r["block_pickup_mm"] is not None
        ]
        yield dict(
            arm=arm,
            n=n,
            success=ok,
            wilson_low_pct=round(100 * (center - delta), 1),
            wilson_high_pct=round(100 * (center + delta), 1),
            lost=sum(controls[r["seed"]] > r["success"] for r in group),
            gained=sum(controls[r["seed"]] < r["success"] for r in group),
            **{
                k: sum(r[k] for r in group)
                for k in (
                    "vial_command",
                    "vial_grasp",
                    "vial_stable",
                    "block_command",
                    "block_grasp",
                    "block_stable",
                    "marker_target",
                )
            },
            block_mean_pickup_mm=round(sum(errors) / len(errors), 2)
            if errors
            else None,
            timeouts=sum("timeout" in r["violations"].split("|") for r in group),
            other_violations=sum(
                bool(set(r["violations"].split("|")) - {"", "timeout"}) for r in group
            ),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    rows = verify(args.root, args.report)
    if args.summary:
        rows = list(summarize(rows))
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
