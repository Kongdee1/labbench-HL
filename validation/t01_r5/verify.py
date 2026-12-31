"""Recheck R5 pairs offline using the v1 replay, diagnostics and Wilson formulas."""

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
from validation.t01.verify import diagnostics
from validation.t01.vision import calibrate, sha
from .run import LOCK, PLAN, ROOT, TICK, frozen, git
from .vision import perturb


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
        key = "validation/t01_r5/" + name
        if not (
            sha((ROOT / key).read_bytes())
            == record["inputs_sha256"][key]
            == sha(git("show", record["commit"] + ":" + key))
        ):
            raise ValueError(f"Validation code or protocol mismatch: {name}")


def verify(root, report):
    record = json.loads(report.read_text())
    check_design(record)
    if (root / "policy.py").read_bytes() != frozen().source:
        raise ValueError("Snapshot mismatch")
    clean = {}
    clean_actions = {}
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
            or len(data["frames"]) != n + 1
        ):
            raise ValueError(f"Score or budget mismatch: {trace}")
        if trial["input_sha256"] is not None:
            rgb = np.asarray(Image.open(directory / "input.png"))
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
        # Post-hoc description only. Paired actions do not affect any grade.
        if arm == "clean":
            clean_actions[seed] = data["actions"]
        rows.append(
            dict(
                diagnostics(data, score, view),
                collision_ticks=score["collision_ticks"],
                same_actions_as_clean=int(data["actions"] == clean_actions[seed]),
            )
        )
    return rows


def summarize(rows):
    expected = [(arm, seed) for arm in PLAN["arms"] for seed in PLAN["seeds"]]
    if [(r["arm"], r["seed"]) for r in rows] != expected:
        raise ValueError("Incomplete diagnostics")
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
            block_missed_grasp=sum(
                r["block_command"] - r["block_grasp"] for r in group
            ),
            collision_ticks=sum(r["collision_ticks"] for r in group),
            same_actions_as_clean=sum(r["same_actions_as_clean"] for r in group),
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
