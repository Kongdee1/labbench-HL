"""Public development checks. Outputs are incompatible with the official leaderboard."""

import hashlib
import json
from pathlib import Path
import platform
import subprocess
from tempfile import TemporaryDirectory
import mujoco
import numpy as np
import PIL
from benchmark.isolation import FrozenPolicy
from benchmark.runner import rollout
from experiments.contact.v2 import run as contact
from experiments.contact.v3 import bench, model
from experiments.dry_handoff.v1.trial import trial
from .cell import CONFIG, HERE, ROOT, development


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare():
    rows = []
    for task in ("grip", "dock"):
        for version, path in (("v2", contact.HERE), ("bench", HERE)):
            file = path / f"{task}.py"
            cases = [
                (seed, group) for group in contact.GROUPS[task] for seed in (701, 702)
            ]
            batch = contact.batch((task, version, file.read_bytes(), cases))
            for row, _ in batch:
                rows.append(dict(task=task, sha256=digest(file), **row))
    return rows


def simulate(tmp):
    handoff = ROOT / "policies/dry_handoff/h2.py"
    sort = ROOT / "experiments/t01_dev/r5/clean/winner.py"
    dry = []
    for group in ("nominal", "vision", "mechanical", "occupied", "wrong", "bystander"):
        for seed, start in [(701, "A"), (702, "B")]:
            case = dict(group=group, seed=seed, start=start)
            row = trial((handoff, digest(handoff), f"{group}-{seed}", case, tmp))
            row.pop("wall_s")
            dry.append(row)
    parts = [bench.trial(name, seed) for name in model.PARTS for seed in (0, 701)]
    report = rollout(FrozenPolicy(sort.read_bytes()), 701, tmp / "sort")
    return dict(
        handoff=dry,
        parts=parts,
        sort=dict(seed=701, sha256=digest(sort), score=report["score"]),
    )


def main():
    with development(), TemporaryDirectory() as tmp:
        result = dict(contact=compare(), **simulate(Path(tmp)))
    result.update(
        stage="development",
        config=digest(CONFIG),
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mujoco.__version__,
        pillow=PIL.__version__,
        commit=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
    )
    print(json.dumps(result, indent=2, allow_nan=False, default=lambda v: v.item()))


if __name__ == "__main__":
    main()
