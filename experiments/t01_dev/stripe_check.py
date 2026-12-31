"""Post-search paired checks on recorded actions and hash-matched RGB frames."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from discovery.verify import verify
from labbench.api import Action
from labbench.sim import Workcell
from labbench.task import T01
from .audit import IMAGE_TICK, MOVEMENT_TICKS, block_error_mm


def inspect_rgb(rgb):
    """Inspect two large interior teal patches independently of policy code."""
    supply = rgb[:, :320]
    r, g, b = supply.astype(float).transpose(2, 0, 1)
    mask = (g > 1.6 * r) & (b > 1.6 * r) & (g > 50)
    patches = []
    while mask.any():
        pixels = [divmod(int(mask.argmax()), mask.shape[1])]
        mask[pixels[0]] = False
        for y, x in pixels:
            y0, x0 = max(y - 1, 0), max(x - 1, 0)
            neighbours = mask[y0 : y + 2, x0 : x + 2]
            pixels.extend((y0 + i, x0 + j) for i, j in zip(*np.nonzero(neighbours)))
            neighbours[:] = False
        if len(pixels) < 32:
            continue
        rows, cols = np.array(pixels).T
        if cols.min() > 0 and cols.max() < 319 and rows.min() > 0 and rows.max() < 479:
            patches.append((rows, cols))
    if len(patches) != 2:
        return None, None, None
    (top, x), (bottom, u) = sorted(patches, key=lambda p: p[0].mean())
    gap = bottom.min() - top.max() - 1
    columns = np.intersect1d(x, u)
    votes = 0
    for j in columns:
        stripe = supply[top[x == j].max() + 1 : bottom[u == j].min(), j]
        if 1 <= len(stripe) <= 10:
            white = (stripe.min(axis=1) > 110) & (np.ptp(stripe, axis=1) < 55)
            votes += int(white.mean() >= 0.5)
    return gap, votes, len(columns)


def metrics(trace, score):
    dx, dy = block_error_mm(trace)
    error = None if dx is None else round(math.hypot(dx, dy), 2)
    goal = dict(T01.destinations)["block"]
    final = trace["frames"][-1]["objects"]["block"]["pose"]["xyz_m"]
    return (
        error,
        round(1000 * math.dist(final[:2], goal[:2]), 2),
        int(score["success"]),
    )


def compare(folder, report, output):
    selected = verify(folder, report)
    record = json.loads(report.read_text())
    if record.get("round_id") != 3:
        raise ValueError("Expected round three")
    arms = [record["comparison"], *record["iterations"]]
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        [
            "seed",
            "bbox_gap_px",
            "white_columns",
            "shared_columns",
            "v0_target_changed",
            *[
                f"{arm}_{metric}"
                for arm in ("r2", "r3")
                for metric in ("pickup_mm", "final_xy_mm", "success")
            ],
            "rgb_sha256",
        ]
    )
    start = IMAGE_TICK + MOVEMENT_TICKS
    with Workcell() as cell:
        for index, trial in enumerate(arms[0]["trials"]):
            seed = trial["seed"]
            results = {}
            for arm in arms:
                name = arm["version"]
                with gzip.open(
                    folder / name / str(seed) / "trace.json.gz", "rt"
                ) as stream:
                    trace = json.load(stream)
                feedback = trace["joints_forces_rgb_sha256"][IMAGE_TICK]
                actions = trace["actions"]
                if name == "r2-v2":
                    sensors, prefix, original = (
                        feedback,
                        actions[:start],
                        actions[start],
                    )
                    cell.reset(seed=seed)
                    for action in actions[:IMAGE_TICK]:
                        obs = cell.step(Action(**action))
                    digest = hashlib.sha256(obs.rgb).hexdigest()
                    if digest != sensors[2]:
                        raise ValueError("RGB reconstruction mismatch")
                    evidence = inspect_rgb(obs.rgb)
                if feedback != sensors or actions[:start] != prefix:
                    raise ValueError(f"Unpaired image or approach on seed {seed}")
                if name == "v0":
                    changed = int(actions[start] != original)
                results[name] = metrics(trace, arm["trials"][index]["score"])
            writer.writerow(
                [
                    seed,
                    *evidence,
                    changed,
                    *results["r2-v2"],
                    *results[selected],
                    digest,
                ]
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    compare(args.folder, args.report, sys.stdout)
