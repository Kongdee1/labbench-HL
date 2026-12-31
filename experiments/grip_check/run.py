"""Paired engineering diagnostic. Never distribute to clean-room policy agents."""

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean

import numpy as np

from labbench.api import Action, Sensors
from labbench.sim import Workcell

ROOT = Path(__file__).resolve().parents[2]
OFFSETS = (8, 12, 14, 16, 18, 22)
SEEDS = range(24)


def gap_mm(closed: Sensors) -> float:
    return 1000 * sum(closed.joints_m[3:5])


def load_n(empty: list[Sensors], probe: list[Sensors]) -> float:
    def average_z(samples):
        return fmean(s.forces_n[2] for s in samples[-5:])

    return average_z(probe) - average_z(empty)


def checks(gap: float, load: float) -> tuple[bool, bool]:
    return gap > 22, gap > 22 and load >= 0.10


def held(rise_mm, touching):
    return (
        rise_mm >= 50
        and {"left_pad", "right_pad"} <= touching
        and "table" not in touching
    )


def label_sample(cell, rest):
    rise = 1000 * (cell.oracle().objects["vial"].xyz_m[2] - rest)
    touching = set()
    for c in cell._data.contact:
        pair = {cell._model.geom(g).name for g in c.geom}
        if "vial_shell" in pair:
            touching.update(pair)
    return rise, held(rise, touching)


def trial(cell, axis, offset_mm):
    cell.restart()

    def advance(action, n):
        return [cell.step(action) for _ in range(n)]

    empty = advance(Action(), 20)
    x, y, rest = cell.oracle().objects["vial"].xyz_m
    x += offset_mm / 1000 if axis == "x" else 0
    y += offset_mm / 1000 if axis == "y" else 0
    advance(Action(x, y), 70)
    advance(Action(x, y, 0.006), 50)
    closed = advance(Action(x, y, 0.006, 0.020), 32)[-1]
    gap = gap_mm(closed)
    probe = advance(Action(x, y, 0.018, 0.020), 20)
    load = load_n(empty, probe)
    a, b = checks(gap, load)
    final = Action(x, y, 0.065, 0.020)
    advance(final, 34)
    samples = []
    for _ in range(11):
        cell.step(final)
        samples.append(label_sample(cell, rest))
    if abs(cell.observe().time_s - 4.74) > 1e-8 or cell._data.warning.number.any():
        raise RuntimeError("Simulation warning or time mismatch")
    return dict(
        axis=axis,
        offset_mm=offset_mm,
        gap_mm=gap,
        load_n=load,
        pass_a=int(a),
        pass_b=int(b),
        min_rise_mm=min(r for r, _ in samples),
        held=int(all(ok for _, ok in samples)),
    )


def counts(rows, key):
    return [
        sum(r[key] == p and r["held"] == h for r in rows)
        for p, h in [(1, 0), (0, 1), (1, 1), (0, 0)]
    ]


def rates(c):
    fp, fn, tp, tn = np.asarray(c, dtype=float).T
    with np.errstate(invalid="ignore"):
        return np.stack([fp / (fp + tp), fp / (fp + tn), fn / (fn + tp)], axis=-1)


def summarize(groups):
    matrices = [
        np.array([counts(g, key) for g in groups]) for key in ("pass_a", "pass_b")
    ]
    a, b = matrices
    indexes = np.random.default_rng(2026).integers(
        len(groups), size=(5000, len(groups))
    )
    diffs = rates(b[indexes].sum(axis=1)) - rates(a[indexes].sum(axis=1))
    return {
        "count_order": ["false_pass", "false_reject", "true_pass", "true_reject"],
        "rate_order": [
            "failed_among_passes",
            "pass_among_failures",
            "reject_among_successes",
        ],
        "A": a.sum(axis=0).tolist(),
        "B": b.sum(axis=0).tolist(),
        "B_minus_A": (rates(b.sum(axis=0)) - rates(a.sum(axis=0))).tolist(),
        "paired_seed_bootstrap_95_low_high": np.nanpercentile(
            diffs, [2.5, 97.5], axis=0
        ).tolist(),
    }


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for development data")
    output = parser.parse_args().output
    dirty = bool(command("git", "status", "--porcelain"))
    output.mkdir(parents=True, exist_ok=False)
    timestamp = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    groups = []
    with Workcell(rgb=False) as cell:
        for seed in SEEDS:
            cell.reset(seed=seed)
            rows = [trial(cell, "center", 0)]
            for axis in ("x", "y"):
                for size in OFFSETS:
                    for sign in (-1, 1):
                        rows.append(trial(cell, axis, size * sign))
            groups.append([{"seed": seed, **r} for r in rows])
    elapsed = time.monotonic() - start
    csv_path = output / "trials.csv"
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=groups[0][0], lineterminator="\n")
        writer.writeheader()
        for group in groups:
            writer.writerows(group)
    record = dict(
        track="development/oracle-fixture",
        timestamp_utc=timestamp,
        version=command("git", "rev-parse", "HEAD"),
        dirty=dirty,
        policy="fixed diagnostic and two sensor checks, v1",
        full_script_sha256=sha(Path(__file__)),
        full_script_bytes=Path(__file__).stat().st_size,
        protocol_sha256=sha(Path(__file__).with_name("PROTOCOL.md")),
        trials_sha256=sha(csv_path),
        seeds=list(SEEDS),
        steps_per_trial=237,
        simulation_wall_s=elapsed,
        platform=platform.platform(),
        python=platform.python_version(),
        dependencies=command(
            sys.executable, "-m", "pip", "list", "--format=freeze"
        ).splitlines(),
        summary=summarize(groups),
    )
    (output / "record.json").write_text(
        json.dumps(record, indent=2, allow_nan=False) + "\n"
    )
    print(record["summary"], elapsed)


if __name__ == "__main__":
    main()
