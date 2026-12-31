"""Freeze before drawing validation starts. Run paired DH1 trials and audit saved traces."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import platform
from random import SystemRandom
import subprocess
import time

import mujoco
import numpy as np
import PIL
from PIL import Image

from .physics import sample
from .judge import evaluate
from .trial import trial

D = Path("experiments/dry_handoff/v1")
P = Path("policies/dry_handoff")
FILES = [D / (s + ".py") for s in "run trial judge physics worker isolation".split()]
FILES += [
    Path(p)
    for p in ("benchmark/worker.py", "benchmark/isolation.py", "labbench/api.py")
]
FILES += [D / "PROTOCOL.md", D / "TASK.md"]


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def write(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def manifest(names):
    files = FILES + [P / (name + ".py") for name in names]
    versions = dict(
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mujoco.__version__,
        pillow=PIL.__version__,
        system=platform.platform(),
    )
    return dict(
        policies=names, versions=versions, hashes={str(p): checksum(p) for p in files}
    )


def cases(validation):
    groups = dict(nominal=3, vision=3, mechanical=3, occupied=3)
    if validation:
        groups = dict(
            nominal=30, vision=30, mechanical=30, occupied=30, wrong=12, bystander=12
        )
    n = sum(groups.values())
    seeds = iter(
        SystemRandom().sample(range(2**40, 2**41), n)
        if validation
        else range(701, 701 + n)
    )
    return {
        f"{group}-{i+1:02}": dict(seed=next(seeds), group=group, start="AB"[i % 2])
        for group, count in groups.items()
        for i in range(count)
    }


def require(condition, label):
    if not condition:
        raise ValueError(label)


def audit(folder, case, actual, sha):
    """Regrade from NPZ. Independently check image, trace and cross-leg continuity."""
    require(json.loads((folder / "run.json").read_text()) == actual, folder)
    require(actual["sha256"] == sha and actual["case_id"] == folder.name, folder)
    require(all(actual[k] == v for k, v in case.items()), folder)
    scene = sample(**case)
    previous = None
    a, b = scene.start, scene.end
    legs = actual["legs"]
    expected_count = 1 + int(legs[0]["ok"] and legs[0]["expected"] == "done")
    require(
        len(legs) == expected_count and actual["ok"] == all(t["ok"] for t in legs),
        folder,
    )
    for i, t in enumerate(legs):
        with Image.open(folder / f"{i}.png") as im:
            image = np.array(im)
        with np.load(folder / f"{i}.npz", allow_pickle=False) as raw:
            q, vel, flags = raw["q"], raw["vel"], raw["flags"]
        if previous is not None:
            require(
                np.array_equal(previous[0], q[0])
                and np.array_equal(previous[1], vel[0]),
                folder,
            )
        previous = q[-1], vel[-1]
        digest = sha256()
        for arr in (image, q, vel, flags):
            digest.update(arr.tobytes())
        require(digest.hexdigest() == t["digest"] and t["direction"] == a + b, folder)
        again = evaluate(scene, a, b, t["status"], len(t["commands"]), q, vel, flags)
        require(all(t[k] == v for k, v in again.items()), folder)
        a, b = b, a


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("action", choices=["freeze", "draw", "run", "audit"])
    arg.add_argument("batch")
    arg.add_argument("policies", nargs="*")
    arg.add_argument("--output", type=Path, default=Path("results"))
    args = arg.parse_args()
    batch = args.batch
    validation = batch == "validation"
    plan = D / (batch + "-lock.json")
    starts = D / ("validation.json" if validation else "dev.json")
    if args.action == "freeze":
        require(bool(args.policies), "missing policies")
        write(plan, manifest(args.policies))
        return
    lock = json.loads(plan.read_text())
    names = lock["policies"]
    require(manifest(names) == lock, "environment or source changed")
    if args.action == "draw":
        write(starts, cases(validation))
        return
    sample_plan = json.loads(starts.read_text())
    require(
        len(set(c["seed"] for c in sample_plan.values())) == len(sample_plan),
        "duplicate",
    )
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    for name in names:
        phase = (
            "validation"
            if validation
            else ("baseline" if name == "fixed" else "development")
        )
        raw = args.output / phase / ("dh1-" + batch) / name
        policy = P / (name + ".py")
        sha = lock["hashes"][str(policy)]
        if args.action == "run":
            raw.mkdir(parents=True, exist_ok=False)
            started = time.monotonic()
            jobs = [(policy.resolve(), sha, i, c, raw) for i, c in sample_plan.items()]
            with ProcessPoolExecutor(max_workers=6) as pool:
                trials = list(pool.map(trial, jobs))
            write(
                raw / "report.json",
                dict(
                    revision=revision,
                    lock=checksum(plan),
                    sample=checksum(starts),
                    finished=datetime.now(timezone.utc).isoformat(),
                    wall_s=round(time.monotonic() - started, 3),
                    trials=trials,
                ),
            )
        report = json.loads((raw / "report.json").read_text())
        require(
            report["lock"] == checksum(plan) and report["sample"] == checksum(starts),
            raw,
        )
        trials = report["trials"]
        for (ident, case), rec in zip(sample_plan.items(), trials, strict=True):
            audit(raw / ident, case, rec, sha)
        stats = Counter((rec["group"], rec["legs"][-1]["reason"]) for rec in trials)
        print(batch, name, report["wall_s"], stats, flush=True)


if __name__ == "__main__":
    main()
