"""Audit R4 source, pairing, selection and replay. No control program is imported."""

import argparse
import csv
import gzip
import json
import math
import shutil
from dataclasses import asdict
from pathlib import Path

import numpy as np
from PIL import Image

from benchmark.runner import replay
from benchmark.t01 import MAX_STEPS, VERSION
from labbench.task import T01
from validation.t01.verify import diagnostics
from validation.t01.vision import calibrate, sha
from .round4 import (
    FILES,
    LOCK,
    PLAN,
    ROOT,
    TICK,
    camera,
    candidate,
    check_split,
    frozen,
)
from .run import propose, rank, wilson


def targets(actions):
    """Project actual commanded pickup XY at the unchanged R3 reference heights."""
    pixels = {}
    focal = 240 / math.tan(math.radians(37 / 2))
    for start in (TICK, TICK + 430):
        if len(actions) <= start + 220:
            continue
        move = actions[start + 220]
        for name, goal in T01.destinations:
            if not isinstance(move, dict) or (move["x"], move["y"]) != goal[:2]:
                continue
            x, y = actions[start]["x"], actions[start]["y"]
            height = 0.026 if name == "block" else 0.020
            ratio = (y + 0.96) / (0.84 - height)
            v = (0.61 * ratio - 0.7924) / (0.61 + 0.7924 * ratio)
            depth = (0.84 - height) / (0.61 - 0.7924 * v)
            pixels[name] = [
                round(320 + focal * x / depth, 2),
                round(240 - focal * v, 2),
            ]
    return pixels


def verify_design(root, report):
    check_split(PLAN)
    if (
        report["lock"] != LOCK
        or report["plan"] != PLAN
        or report["version"] != VERSION
        or report["max_steps"] != MAX_STEPS
        or len(report["search"]) != PLAN["versions"]
        or set(report["comparison"]) != {"r3", "r4"}
    ):
        raise ValueError("Wrong protocol or incomplete experiment")
    if report["inputs_sha256"] != {f: sha((ROOT / f).read_bytes()) for f in FILES}:
        raise ValueError("Changed inputs")
    history = []
    arms = []
    for i, row in enumerate(report["search"]):
        setting = propose(history, 4)
        if row["name"] != f"v{i}" or row["settings"] != setting:
            raise ValueError("Unexpected proposal")
        history.append((setting, row["ranks"]))
        arms.append(("search", row["name"], candidate(setting), row))
    best = max(report["search"], key=lambda row: row["rank"])
    choice = json.loads((root / "selection.json").read_text())
    if (
        choice != report["selection"]
        or report["selected"] != best["name"]
        or choice["version"] != best["name"]
        or choice["settings"] != best["settings"]
        or choice["sha256"] != best["sha256"]
    ):
        raise ValueError("Selection mismatch")
    for name, policy in (("r3", frozen()), ("r4", candidate(best["settings"]))):
        arms.append(("comparison", name, policy, report["comparison"][name]))
    for phase, name, policy, row in arms:
        folder = root / phase / name
        if (
            (folder / "policy.py").read_bytes() != policy.source
            or row["sha256"] != policy.sha256
            or row["source_bytes"] != len(policy.source)
        ):
            raise ValueError("Changed frozen source")
        conditions = PLAN["arms"] + (
            PLAN["additional"] if phase == "comparison" else []
        )
        expected = [(a, s) for a in conditions for s in PLAN[phase]]
        if [(t["arm"], t["seed"]) for t in row["trials"]] != expected:
            raise ValueError("Unexpected, missing or duplicate trial")
        ranks = {
            a: list(rank([t for t in row["trials"] if t["arm"] == a]))
            for a in conditions
        }
        if ranks != row["ranks"] or list(rank(row["trials"])) != row["rank"]:
            raise ValueError("Rank mismatch")
    return arms


def verify(root, report):
    controls = {}
    for phase, name, policy, row in verify_design(root, report):
        for trial in row["trials"]:
            seed, arm = trial["seed"], trial["arm"]
            folder = root / phase / name / arm / str(seed)
            trace = folder / "trace.json.gz"
            if sha(trace.read_bytes()) != trial["trace_sha256"]:
                raise ValueError(f"Trace mismatch: {trace}")
            with gzip.open(trace, "rt") as stream:
                data = json.load(stream)
            score = json.loads(json.dumps(asdict(replay(trace))))
            if (
                data["seed"] != seed
                or data["arm"] != arm
                or data["track"] != PLAN["track"]
                or data["policy_sha256"] != policy.sha256
                or score != trial["score"]
                or (not data["abort"] and score["steps"] != MAX_STEPS)
                or len(data["actions"])
                != score["steps"] + int(data["abort"] == "invalid_action")
            ):
                raise ValueError(f"Replay mismatch: {trace}")
            view = report["views"][str(seed)]
            if trial["input_sha256"]:
                rgb = np.asarray(Image.open(folder / "input.png"))
                feedback = data["joints_forces_rgb_sha256"][TICK]
                prefix = (
                    data["actions"][:TICK],
                    data["frames"][: TICK + 1],
                    feedback[:2],
                )
                if seed not in controls:
                    if (
                        arm != "clean"
                        or calibrate(rgb, PLAN[phase].index(seed)) != view
                    ):
                        raise ValueError("Wrong calibration")
                    controls[seed] = (prefix, rgb)
                initial, clean = controls[seed]
                if (
                    initial != prefix
                    or sha(rgb) != feedback[2]
                    or sha(rgb) != trial["input_sha256"]
                    or not np.array_equal(rgb, camera(clean, arm, view))
                ):
                    raise ValueError(f"Unpaired sensor input: {trace}")
            elif score["steps"] >= TICK or not data["abort"]:
                raise ValueError("Missing sensor input")
            yield dict(
                phase=phase,
                version=name,
                **diagnostics(data, score, view),
                pixels=targets(data["actions"]),
                input_sha256=trial["input_sha256"],
            )


def summarize(rows):
    for phase, name, arm in dict.fromkeys(
        (r["phase"], r["version"], r["arm"]) for r in rows
    ):
        group = [
            r
            for r in rows
            if (r["phase"], r["version"], r["arm"]) == (phase, name, arm)
        ]
        n = len(group)
        ok = sum(r["success"] for r in group)
        lo, hi = wilson(ok, n)
        errors = [
            r["block_pickup_mm"] for r in group if r["block_pickup_mm"] is not None
        ]
        yield dict(
            phase=phase,
            version=name,
            arm=arm,
            n=n,
            success=ok,
            low95_pct=round(100 * lo, 1),
            high95_pct=round(100 * hi, 1),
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


def teal_areas(rgb, bounds, stretch):
    """Offline 8-connected areas in the calibrated block window, excluding the marker."""
    supply = rgb[:, :320].astype(float)
    if stretch:
        span = np.ptp(supply)
        if span < 16:
            return []
        supply = (supply - supply.min()) * (255 / span)
    left, top, right, bottom = bounds
    r, g, b = supply[top - 2 : bottom + 2, left - 2 : right + 2].transpose(2, 0, 1)
    teal = (g > 1.6 * r) & (b > 1.6 * r) & (g > 50)
    points = set(zip(*np.nonzero(teal)))
    areas = []
    while points:
        group = [points.pop()]
        for row, col in group:
            for y in range(row - 1, row + 2):
                for x in range(col - 1, col + 2):
                    if (y, x) in points:
                        points.remove((y, x))
                        group.append((y, x))
        if len(group) >= 32:
            areas.append(len(group))
    return sorted(areas, reverse=True)


def export(root, report, out):
    rows = list(verify(root, report))
    out.mkdir(parents=True, exist_ok=True)
    for filename, items in (
        ("episodes.csv", rows),
        ("summary.csv", list(summarize(rows))),
    ):
        with (out / filename).open("x") as stream:
            writer = csv.DictWriter(
                stream,
                [k for k in items[0] if k != "pixels"],
                extrasaction="ignore",
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(items)
    frames = out / "frames"
    frames.mkdir()
    panel = {}
    components = []
    for row in rows:
        if row["phase"] != "comparison":
            continue
        seed, arm, name = str(row["seed"]), row["arm"], row["version"]
        pair = panel.setdefault(seed, {}).setdefault(arm, {})
        if name == "r3":
            src = root / "comparison" / name / arm / seed / "input.png"
            shutil.copyfile(src, frames / f"{seed}-{arm}.png")
            rgb = np.asarray(Image.open(src))
            bounds = report["views"][seed]["bounds"]
            components.append(
                [seed, arm]
                + [
                    "|".join(map(str, teal_areas(rgb, bounds, stretch)))
                    for stretch in (False, True)
                ]
            )
        pair[name] = {
            key: row[key]
            for key in (
                "success",
                "pixels",
                "marker_target",
                "block_pickup_mm",
                "vial_stable",
                "block_stable",
            )
        }
    with (out / "components.csv").open("x") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["seed", "arm", "original_px", "stretched_px"])
        writer.writerows(components)
    (out / "panel.js").write_text(
        "const panel = " + json.dumps(panel, separators=(",", ":")) + ";\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    if args.export:
        export(args.root, report, args.export)
    else:
        print("Verified", len(list(verify(args.root, report))), "trials")
