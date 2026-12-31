"""Verify R5 sampling, proposals, frozen policy bytes, input pairs and trusted scores."""

import argparse
import csv
import gzip
import json
import shutil
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image

from benchmark.runner import replay
from benchmark.t01 import MAX_STEPS, VERSION
from validation.t01.run import git
from validation.t01.verify import diagnostics
from validation.t01.vision import calibrate, sha
from .round5 import (
    ARCHIVE,
    LOCK,
    PLAN,
    TICK,
    baseline,
    camera,
    candidate,
    check_split,
    propose,
    rank,
    regressions,
    snapshot,
)
from . import round5_clean
from .verify_round4 import summarize, teal_areas


def check_samples(phase, seeds, views, plan=PLAN):
    if phase in ("search", "challenge"):
        pool = plan[phase + "_pool"]
        required = {1: 2, 2: 2} if phase == "search" else {1: 3}
        if phase == "search" and plan == round5_clean.PLAN:
            required = {1: 12}
        expected = []
        for i, seed in enumerate(pool):
            count = len(views[str(seed)]["areas"])
            if required.get(count, 0):
                expected.append(seed)
                required[count] -= 1
            if not any(required.values()):
                size = plan["workers"]
                draw = pool[: (i // size + 1) * size]
                break
        else:
            raise ValueError("Incomplete screen")
    elif phase == "regression":
        draw = expected = list(dict.fromkeys(s for _, s in regressions()))
    else:
        draw = expected = plan["comparison"]
    if expected != seeds or set(views) != set(map(str, draw)):
        raise ValueError("Changed draw, sampling order or sample size")


def design(report):
    extra = report["plan"] == round5_clean.PLAN
    plan = round5_clean.PLAN if extra else PLAN
    (round5_clean.check_split if extra else check_split)(plan)
    prior = baseline()
    panels = {"comparison", "challenge", "regression"}
    if (
        report["plan"] != plan
        or report["version"] != VERSION
        or report["max_steps"] != MAX_STEPS
        or report["inputs_sha256"] != (round5_clean.snapshot() if extra else snapshot())
        or report["lock"] != LOCK
        or report["baseline"] != prior.sha256
        or len(report["search"]) != PLAN["versions"]
        or set(report["panels"]) != panels
        or set(report["views"]) != panels | {"search"}
        or set(report["samples"]) != set(report["views"])
    ):
        raise ValueError("Protocol, frozen inputs or panels changed")
    for path, digest in report["inputs_sha256"].items():
        if sha(git("show", report["commit"] + ":" + path)) != digest:
            raise ValueError(f"Changed source at recorded commit: {path}")
    for phase, seeds in report["samples"].items():
        check_samples(phase, seeds, report["views"][phase], plan)
    history = []
    groups = []
    for i, row in enumerate(report["search"]):
        value = propose(history)
        if row["name"] != f"v{i}" or row["inner_pct"] != value:
            raise ValueError("Changed search order or settings")
        history.append((value, row["rank"]))
        groups.append(("search", row["name"], candidate(value), row))
    best = max(report["search"], key=lambda row: row["rank"])
    choice = report["selection"]
    if (
        choice["version"] != best["name"]
        or choice["sha256"] != best["sha256"]
        or choice["inner_pct"] != best["inner_pct"]
        or datetime.fromisoformat(choice["selected_utc"])
        <= datetime.fromisoformat(report["started_utc"])
    ):
        raise ValueError("Wrong selection")
    winner = candidate(choice["inner_pct"])
    for phase, versions in report["panels"].items():
        if set(versions) != ({"r5"} if phase == "regression" else {"r4", "r5"}):
            raise ValueError("Missing comparison arm")
        for name, row in versions.items():
            groups.append((phase, name, prior if name == "r4" else winner, row))
    for phase, name, policy, row in groups:
        trials = row["trials"]
        jobs = (
            regressions()
            if phase == "regression"
            else [
                (a, s)
                for a in plan["arms"]
                + ([] if phase == "search" else plan["additional"])
                for s in report["samples"][phase]
            ]
        )
        if [(t["arm"], t["seed"]) for t in trials] != jobs:
            raise ValueError("Reordered, missing or duplicate trial")
        ranks = {
            a: list(rank([t for t in trials if t["arm"] == a]))
            for a in set(a for a, _ in jobs)
        }
        if (
            ranks != row["ranks"]
            or list(rank(trials)) != row["rank"]
            or policy.sha256 != row["sha256"]
            or len(policy.source) != row["source_bytes"]
        ):
            raise ValueError("Wrong source or ranking")
    return groups


def read_rgb(path):
    with Image.open(path) as image:
        return np.array(image)


def verify(root, report):
    if (
        json.loads((root / "selection.json").read_text()) != report["selection"]
        or json.loads((root / "report.json").read_text()) != report
    ):
        raise ValueError("Archive differs from run")
    controls = {}
    with (ARCHIVE / "episodes.csv").open() as stream:
        old = {
            (r["arm"], int(r["seed"])): r
            for r in csv.DictReader(stream)
            if r["version"] == "r4"
        }
    for phase, name, policy, row in design(report):
        folder = root / phase / name
        if (folder / "policy.py").read_bytes() != policy.source:
            raise ValueError("Changed local policy")
        for trial in row["trials"]:
            seed, arm = trial["seed"], trial["arm"]
            dest = folder / arm / str(seed)
            trace = dest / "trace.json.gz"
            if (
                sha(trace.read_bytes()) != trial["trace_sha256"]
                or json.loads((dest / "trial.json").read_text()) != trial
            ):
                raise ValueError(f"Archive mismatch at {dest}")
            with gzip.open(trace, "rt") as stream:
                data = json.load(stream)
            score = json.loads(json.dumps(asdict(replay(trace))))
            if (
                score != trial["score"]
                or data["seed"] != seed
                or data["arm"] != arm
                or data["policy_sha256"] != policy.sha256
                or data["track"] != PLAN["track"]
                or (not data["abort"] and score["steps"] != MAX_STEPS)
                or len(data["actions"])
                != score["steps"] + int(data["abort"] == "invalid_action")
                or len(data["frames"]) != score["steps"] + 1
            ):
                raise ValueError(f"Replay mismatch at {dest}")
            view = report["views"][phase][str(seed)]
            rgb = read_rgb(dest / "input.png")
            feedback = data["joints_forces_rgb_sha256"][TICK]
            prefix = (data["actions"][:TICK], data["frames"][: TICK + 1], feedback[:2])
            if seed not in controls:
                clean = (
                    read_rgb(ARCHIVE / "frames" / f"{seed}-clean.png")
                    if phase == "regression"
                    else rgb
                )
                calibration = calibrate(clean, 0)
                calibration["areas"] = teal_areas(clean, calibration["bounds"], True)
                if view != calibration:
                    raise ValueError("Wrong calibration")
                controls[seed] = (prefix, clean)
            initial, clean = controls[seed]
            if (
                initial != prefix
                or not np.array_equal(camera(clean, arm, view), rgb)
                or sha(rgb) != feedback[2]
                or sha(rgb) != trial["input_sha256"]
                or (
                    phase == "regression" and old[arm, seed]["input_sha256"] != sha(rgb)
                )
            ):
                raise ValueError(f"Wrong sensor pair at {dest}")
            areas = teal_areas(rgb, view["bounds"], True)
            commands = json.dumps(
                data["actions"], sort_keys=True, separators=(",", ":")
            ).encode()
            profile = stripe_profile(rgb, view["bounds"])
            yield dict(
                phase=phase,
                version=name,
                **diagnostics(data, score, view),
                components=len(areas),
                areas_px="|".join(map(str, areas)),
                support_columns=len(profile["votes"]),
                width_px=profile["width"],
                actions_sha256=sha(commands),
                input_sha256=sha(rgb),
            )


def stripe_profile(rgb, bounds):
    """Post-hoc column test in the calibration window. No controller imports."""
    supply = rgb[:, :320].astype(float)
    left, top, right, bottom = bounds
    crop = supply[top - 2 : bottom + 2, left - 2 : right + 2]
    span = np.ptp(supply)
    rgb = (crop - supply.min()) * (255 / span) if span >= 16 else np.zeros_like(crop)
    r, g, b = rgb.transpose(2, 0, 1)
    teal = (g > 1.6 * r) & (b > 1.6 * r) & (g > 50)
    white = (rgb.min(axis=2) > 110) & (np.ptp(rgb, axis=2) < 55)
    # Scan each pair of consecutive teal runs independently of the control code.
    votes = []
    for x, col in enumerate(teal.T):
        edges = np.flatnonzero(np.diff(np.r_[False, col, False])).reshape(-1, 2)
        for (a, b), (c, d) in zip(edges, edges[1:]):
            if (
                b - a >= 2
                and d - c >= 2
                and c - b <= 10
                and white[b:c, x].mean() >= 0.5
            ):
                votes.append(x)
                break
    cols = np.flatnonzero(teal.any(axis=0))
    width = int(cols[-1] - cols[0] + 1) if len(cols) else 0
    grid = ["".join(map(str, row)) for row in np.where(teal, 1, np.where(white, 2, 0))]
    return dict(grid=grid, votes=votes, width=width)


def paired(rows):
    controls = {
        (r["phase"], r["seed"], r["arm"]): r for r in rows if r["version"] == "r4"
    }
    with (ARCHIVE / "episodes.csv").open() as stream:
        for row in csv.DictReader(stream):
            if row["version"] == "r4" and row["success"] == "0":
                controls["regression", int(row["seed"]), row["arm"]] = row
    for r in rows:
        if r["version"] != "r5":
            continue
        phase, seed, arm = r["phase"], r["seed"], r["arm"]
        old = controls.pop((phase, seed, arm))
        if old["input_sha256"] != r["input_sha256"]:
            raise ValueError("Unpaired observations")
        yield dict(
            phase=phase,
            seed=seed,
            arm=arm,
            components=r["components"],
            areas_px=r["areas_px"],
            same_actions=int(old["actions_sha256"] == r["actions_sha256"])
            if phase != "regression"
            else None,
            r4_success=int(old["success"]),
            r5_success=r["success"],
            r4_command=int(old["block_command"]),
            r5_command=r["block_command"],
            r4_pickup_mm=old["block_pickup_mm"],
            r5_pickup_mm=r["block_pickup_mm"],
            r4_diagnostic=old["diagnostic"],
            r5_diagnostic=r["diagnostic"],
        )
    if controls:
        raise ValueError("Missing follow-up")


def export(root, report, rows, out):
    out.mkdir(parents=True, exist_ok=True)
    pairs = list(paired(rows))
    frames = out / "frames"
    frames.mkdir()
    profiles = []
    for pair in pairs:
        seed, arm = str(pair["seed"]), pair["arm"]
        path = root / pair["phase"] / "r5" / arm / seed / "input.png"
        shutil.copyfile(path, frames / f"{seed}-{arm}.png")
        bounds = report["views"][pair["phase"]][seed]["bounds"]
        profile = stripe_profile(read_rgb(path), bounds)
        profiles.append(dict(profile, bounds=bounds))
        pair["support_columns"] = len(profile["votes"])
        pair["width_px"] = profile["width"]
    for filename, items in [
        ("episodes", rows),
        ("summary", list(summarize(rows))),
        ("paired", pairs),
    ]:
        with (out / (filename + ".csv")).open("x") as stream:
            writer = csv.DictWriter(
                stream,
                list(items[0]),
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(items)
    for pair, profile in zip(pairs, profiles):
        pair.update(profile)
    tag = "cleanRun" if report["plan"] == round5_clean.PLAN else "mainRun"
    data = dict(threshold=report["selection"]["inner_pct"], pairs=pairs)
    (out / "panel.js").write_text(
        f"const {tag} = " + json.dumps(data, separators=(",", ":")) + ";\n"
    )
    (out / "winner.py").write_bytes(candidate(report["selection"]["inner_pct"]).source)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text())
    rows = list(verify(args.root, report))
    print("Verified", len(rows), "trials and", len(list(paired(rows))), "pairs")
    if args.export:
        export(args.root, report, rows, args.export)
