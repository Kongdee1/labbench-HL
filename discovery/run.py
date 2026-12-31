"""Trusted public-development driver. Run at the repository root."""

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from benchmark.isolation import FrozenPolicy
from benchmark.runner import rollout
from benchmark.t01 import MAX_STEPS, VERSION

ROOT = Path(__file__).resolve().parents[1]
SEEDS = (30, 31, 32)
ROUNDS = 4


def propose(history):
    # No evaluator, rollouts, seed list or project files in the optimizer.
    bootstrap = """
import json,sys
from benchmark.worker import restrict
restrict()
code,history = json.load(sys.stdin)
scope = {}
exec(compile(code,'<optimizer>','exec'),scope)
print(scope['propose'](history))
"""
    with tempfile.TemporaryDirectory() as empty:
        reply = subprocess.run(
            [sys.executable, "-IB", "-c", bootstrap],
            input=json.dumps([(ROOT / "discovery/propose.py").read_text(), history]),
            cwd=empty,
            env={},
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
    mm = int(reply.stdout)
    if not 14 <= mm <= 32 or any(mm == previous for previous, _ in history):
        raise ValueError("Unapproved or repeated candidate")
    return mm


def candidate(mm):
    source = (ROOT / "policies/t01.py").read_bytes()
    if source.count(b"PLANE_MM = 20\n") != 1:
        raise ValueError("Unexpected policy template")
    return FrozenPolicy(
        source.replace(b"PLANE_MM = 20\n", f"PLANE_MM = {mm}\n".encode())
    )


def rank(results):
    scores = [row["score"] for row in results]
    objects = [obj for score in scores for obj in score["objects"].values()]
    return (
        sum(s["success"] for s in scores),
        -sum(bool(set(s["violations"]) - {"timeout"}) for s in scores),
        sum(o["stable_s"] >= 0.5 for o in objects),
        sum(o["grasped"] for o in objects),
    )


def wilson(k, n):
    z = 1.96
    p = k / n
    mid = p + z * z / (2 * n)
    delta = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return [
        max(0, (mid - delta) / (1 + z * z / n)),
        min(1, (mid + delta) / (1 + z * z / n)),
    ]


def command(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def run(output):
    if command("git", "status", "--porcelain"):
        raise RuntimeError("Commit the experiment inputs first")
    started = time.monotonic()
    report = dict(
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        track="development/sensors",
        version=VERSION,
        commit=command("git", "rev-parse", "HEAD"),
        platform=platform.platform(),
        python=platform.python_version(),
        dependencies=command(
            sys.executable, "-m", "pip", "list", "--format=freeze"
        ).splitlines(),
        files_sha256={
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in (
                "labbench/development.toml",
                "labbench/workcell.xml",
                "policies/t01.py",
                "discovery/propose.py",
            )
        },
        hypothesis="Changing RGB back-projection height can improve pickup alignment and sorting.",
        budget=dict(rounds=ROUNDS, public_seeds=SEEDS, max_steps=MAX_STEPS),
        limitations="Paired development scenes only. No recovery, baseline, held-out or physical runs. Token and per-worker peak memory data unavailable.",
        iterations=[],
    )
    history = []
    output.mkdir(parents=True, exist_ok=False)
    for index in range(ROUNDS):
        mm = propose(history)
        policy = candidate(mm)
        folder = output / f"v{index}"
        folder.mkdir()
        path = folder / "policy.py"
        path.write_bytes(policy.source)
        frozen = FrozenPolicy.load(path, policy.sha256)
        trials = []
        for seed in SEEDS:
            trial = rollout(frozen, seed, folder / str(seed))
            trials.append(trial)
            print(
                index,
                mm,
                seed,
                trial["score"]["success"],
                trial["score"]["violations"],
                flush=True,
            )
        quality = rank(trials)
        history.append((mm, quality))
        report["iterations"].append(
            dict(
                version=f"v{index}",
                plane_mm=mm,
                rank=quality,
                change_mm=mm - history[-2][0] if index else None,
                source_bytes=len(frozen.source),
                sha256=frozen.sha256,
                success_rate=quality[0] / len(SEEDS),
                wilson95=wilson(quality[0], len(SEEDS)),
                trials=trials,
            )
        )
        report["selected"] = max(report["iterations"], key=lambda row: row["rank"])[
            "version"
        ]
        report["wall_s"] = time.monotonic() - started
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id or args.run_id in ("", ".", ".."):
        parser.error("Use a new directory name under results/development")
    run(ROOT / "results/development" / args.run_id)
