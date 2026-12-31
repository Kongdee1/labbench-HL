"""Development and frozen public checks. No hidden evaluation paths."""

import json
import os
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from pathlib import Path
import platform
import random
import subprocess
import sys
import numpy as np
import mujoco as mj
from experiments.arm_reach.v1 import kinematics as k
from .run import HERE, digest, run, policy, rig

ROOT = HERE.parents[2]
TASKS = policy.TASKS
FAULTS = dict(
    estop="estop",
    interrupt="estop",
    busy="interlock",
    occupied="interlock",
    stale="interlock",
    wrong_item="identity",
    overload="overload",
    out_of_reach="travel",
    unlocked="unlocked",
    wrong_tool="dock_denied",
    no_grip="grip_signal",
    lost_lock="lock_feedback",
    jam="torque_stop",
    slip="grip_feedback",
)


def signatures():
    paths = [
        HERE / "PROTOCOL.md",
        *sorted(HERE.glob("*.py")),
        Path(k.__file__),
        k.ARM.resolve(),
        k.SHARED.resolve(),
        k.CONFIG,
    ]
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def meta():
    return dict(
        commit=git("rev-parse", "HEAD"),
        files=signatures(),
        python=platform.python_version(),
        mujoco=mj.__version__,
        numpy=np.__version__,
    )


def write(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")


def play(job):
    task, seed, baseline, dt, fault = job
    r = run(*job)
    r["variation"] = list(rig.variation(seed))
    r["ok"] = r["reason"] == FAULTS.get(fault, "ok") and (
        not fault
        or fault
        in (
            "unlocked",
            "wrong_tool",
            "interrupt",
            "no_grip",
            "jam",
            "lost_lock",
            "slip",
        )
        or not r["steps"]
    )
    return r


def jobs(stage, seed_list):
    for task in TASKS:
        if stage == "development":
            yield task, 0, True, 0.001, ""
            for seed in range(5):
                yield task, seed, False, 0.001, ""
        else:
            yield task, 0, False, 0.0005, ""
            for seed in seed_list:
                yield task, seed, False, 0.001, ""
            for fault in FAULTS:
                if (
                    fault in ("unlocked", "wrong_tool", "lost_lock")
                    and task != "change"
                ):
                    continue
                if fault == "jam" and task != "screw":
                    continue
                if fault in ("no_grip", "slip") and task == "change":
                    continue
                yield task, 0, False, 0.001, fault


def summary(rows):
    return {
        t: {
            group: dict(
                Counter(
                    r["reason"] for r in rows if r["task"] == t and kind(r) == group
                )
            )
            for group in ("baseline", "nominal", "perturbed", "half", "fault")
        }
        for t in TASKS
    }


def kind(row):
    if row["baseline"]:
        return "baseline"
    if row["fault"]:
        return "fault"
    if row["dt"] < 0.001:
        return "half"
    return "perturbed" if row["seed"] else "nominal"


def batch(stage, out, seed_list=()):
    metadata = meta()
    out.mkdir(parents=True, exist_ok=False)
    write(
        out / "meta.json", dict(**metadata, stage=stage, public_seeds=list(seed_list))
    )
    rows = []
    with (
        (out / "rows.jsonl").open("x") as f,
        ProcessPoolExecutor(max_workers=min(6, os.cpu_count() or 1)) as pool,
    ):
        for row in pool.map(play, jobs(stage, seed_list)):
            rows.append(row)
            print(json.dumps(row, allow_nan=False), file=f, flush=True)
    if signatures() != metadata["files"]:
        raise RuntimeError("source changed during run")
    write(out / "summary.json", summary(rows))


def read_rows(folder):
    return [
        json.loads(line) for line in (folder / "rows.jsonl").read_text().splitlines()
    ]


def freeze(folder):
    record = json.loads((folder / "meta.json").read_text())
    if record["files"] != signatures() or git(
        "status", "--porcelain", "--", *signatures()
    ):
        raise ValueError("uncommitted or changed inputs")
    rows = read_rows(folder)
    if len(rows) != len(TASKS) * 6 or not all(
        r["ok"] for r in rows if not r["baseline"]
    ):
        raise ValueError("development incomplete")
    write(
        HERE / "freeze.json",
        dict(**meta(), development=folder.name, rows=digest(folder / "rows.jsonl")),
    )


def validate(out):
    info = json.loads((HERE / "freeze.json").read_text())
    if signatures() != info["files"] or git(
        "status", "--porcelain", "--", str(HERE / "freeze.json")
    ):
        raise ValueError("freeze mismatch")
    # Public reproducible sampling keyed to the committed freeze, independent of case outcomes.
    rng = random.Random(digest(HERE / "freeze.json"))
    batch("validation", out, rng.sample(range(1000000, 2000000000), 10))


if __name__ == "__main__":
    mode, folder = sys.argv[1:]
    if mode == "dev":
        batch("development", Path(folder))
    elif mode == "freeze":
        freeze(Path(folder))
    elif mode == "validate":
        validate(Path(folder))
    else:
        raise ValueError(mode)
