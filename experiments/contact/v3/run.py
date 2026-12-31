"""Freeze engineering inputs and compare physical time steps on matched public cases."""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
import numpy as np
from .bench import trial
from .model import HERE, PARTS, variation

ROOT = HERE.parents[2]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def pin():
    files = [
        HERE / name
        for name in (
            "PLAN.md",
            "model.py",
            "parts.toml",
            "motion.py",
            "bench.py",
            "run.py",
            "sources.json",
        )
    ]
    files.extend(
        ROOT / "labbench" / n
        for n in ("workcell.xml", "scene.py", "api.py", "task.py", "development.toml")
    )
    return {str(f.relative_to(ROOT)): sha256(f.read_bytes()).hexdigest() for f in files}


def save(path, data):
    with path.open("x") as f:
        f.write(json.dumps(data, indent=2, allow_nan=False) + "\n")


def evaluate(job):
    return trial(*job)


def run(out, workers):
    frozen = pin()
    if git("status", "--porcelain") or frozen != json.loads(
        (HERE / "freeze.json").read_text()
    ):
        raise ValueError("require clean tree and matching mechanical inputs")
    out.mkdir(parents=True, exist_ok=False)
    root = 52176
    seeds = [0] + list(
        map(int, np.random.default_rng(root).choice(2**31 - 1, 12, replace=False) + 1)
    )
    cases = [(n, s, dt) for s in seeds for n in PARTS for dt in (0.001, 0.0005)]
    save(
        out / "manifest.json",
        dict(
            stage="public mechanical sensitivity",
            root=root,
            commit=git("rev-parse", "HEAD"),
            inputs=frozen,
            started=datetime.now(timezone.utc).isoformat(),
            platform=platform.platform(),
            python=sys.version,
            dependencies=subprocess.check_output(
                [sys.executable, "-m", "pip", "freeze"], text=True
            ).splitlines(),
            jobs=workers,
            cases=cases,
            draws={s: asdict(variation(s)) for s in seeds},
        ),
    )
    with (
        ProcessPoolExecutor(max_workers=workers) as pool,
        (out / "rows.jsonl").open("x") as stream,
    ):
        rows = []
        for row in pool.map(evaluate, cases):
            rows.append(row)
            print(json.dumps(row, allow_nan=False), file=stream, flush=True)
    assert frozen == pin()
    save(out / "summary.json", summary(rows))


def summary(rows):
    report = {}
    for name in PARTS:
        selected = [r for r in rows if r["name"] == name]
        pairs = [[r for r in selected if r["step_ms"] == dt] for dt in (1, 0.5)]
        a, b = pairs
        assert len(a) == len(b) == 13 and [x["seed"] for x in a] == [
            x["seed"] for x in b
        ]
        report[name] = dict(
            nominal=[r[0]["seated"] for r in pairs],
            picked=[sum(x["picked"] for x in r[1:]) for r in pairs],
            seated=[sum(x["seated"] for x in r[1:]) for r in pairs],
            flips=sum(
                (x["picked"], x["seated"]) != (y["picked"], y["seated"])
                for x, y in zip(a, b)
            ),
            max_z_speed=max(r["max_z_mm_s"] for r in selected),
            max_overlap=max(r["max_pad_overlap_mm"] for r in selected),
            max_force=max(r["peak_z_n"] for r in selected),
        )
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path, nargs="?")
    p.add_argument("--jobs", type=int, default=5)
    a = p.parse_args()
    if a.out is None:
        save(HERE / "freeze.json", pin())
    else:
        run(a.out, a.jobs)
