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


TEMPLATES = {1: "policies/t01.py", 2: "policies/t01_teal.py"}
OPTIMIZERS = {1: "discovery/propose.py", 2: "discovery/propose_teal.py"}


def propose(history, round_id=1):
    # No evaluator, rollouts, seed list or project files in the optimizer.
    bootstrap = """
import json,sys
from benchmark.worker import restrict
restrict()
code,history = json.load(sys.stdin)
scope = {}
exec(compile(code,'<optimizer>','exec'),scope)
print(json.dumps(scope['propose'](history)))
"""
    with tempfile.TemporaryDirectory() as empty:
        reply = subprocess.run(
            [sys.executable, "-IB", "-c", bootstrap],
            input=json.dumps([(ROOT / OPTIMIZERS[round_id]).read_text(), history]),
            cwd=empty,
            env={},
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
    settings = json.loads(reply.stdout)
    if settings in [previous for previous, _ in history]:
        raise ValueError("Repeated candidate")
    if round_id == 1:
        if type(settings) is not int or not 14 <= settings <= 32:
            raise ValueError("Unapproved height")
    elif (
        not isinstance(settings, list)
        or len(settings) != 2
        or not all(type(v) is int for v in settings)
        or settings[0] not in (14, 20, 26, 29)
        or settings[1] not in (0, 10)
    ):
        raise ValueError("Unapproved teal settings")
    return settings


def candidate(mm, gap_px=None):
    source = (ROOT / TEMPLATES[1 if gap_px is None else 2]).read_bytes()
    edits = (
        {"PLANE_MM": (20, mm)}
        if gap_px is None
        else {"TEAL_MM": (20, mm), "GAP_PX": (10, gap_px)}
    )
    for name, (initial, value) in edits.items():
        original = f"{name} = {initial}\n".encode()
        if source.count(original) != 1 or type(value) is not int:
            raise ValueError("Unexpected policy template or setting")
        source = source.replace(original, f"{name} = {value}\n".encode())
    return FrozenPolicy(source)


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


def run(output, round_id=1):
    if command("git", "status", "--porcelain"):
        raise RuntimeError("Commit the experiment inputs first")
    started = time.monotonic()
    report = dict(
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        track="development/sensors",
        round_id=round_id,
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
                TEMPLATES[round_id],
                OPTIMIZERS[round_id],
                "benchmark/t01.py",
            )
        },
        hypothesis=(
            "Changing RGB back-projection height can improve pickup alignment and sorting."
            if round_id == 1
            else "Rejecting trim and joining aligned teal regions across a stripe can improve block pickup without changing vial handling."
        ),
        budget=dict(rounds=ROUNDS, public_seeds=SEEDS, max_steps=MAX_STEPS),
        limitations="Paired development scenes only. No recovery, baseline, held-out or physical runs. Token and per-worker peak memory data unavailable.",
        iterations=[],
    )
    history = []
    output.mkdir(parents=True, exist_ok=False)
    for index in range(ROUNDS):
        settings = propose(history, round_id)
        mm, gap = (settings, None) if round_id == 1 else settings
        policy = candidate(mm, gap)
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
                settings,
                seed,
                trial["score"]["success"],
                trial["score"]["violations"],
                flush=True,
            )
        quality = rank(trials)
        history.append((settings, quality))
        report["iterations"].append(
            dict(
                version=f"v{index}",
                plane_mm=mm,
                rank=quality,
                gap_px=gap,
                change_mm=mm - report["iterations"][-1]["plane_mm"] if index else None,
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
    parser.add_argument("--round", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id or args.run_id in ("", ".", ".."):
        parser.error("Use a new directory name under results/development")
    run(ROOT / "results/development" / args.run_id, args.round)
