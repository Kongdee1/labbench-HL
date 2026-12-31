"""Trusted public-development driver. Run at the repository root."""

import argparse
import hashlib
import json
import math
import multiprocessing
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
EXPANDED = tuple(range(30, 42))
R2_SHA256 = "7cf02cd5f87382c3b8387c01fb75ebb2e7c4c9afb470f9e88e73bc9be7b2c9e6"


TEMPLATES = {
    1: "policies/t01.py",
    2: "policies/t01_teal.py",
    3: "policies/t01_stripe.py",
}
OPTIMIZERS = {
    1: "discovery/propose.py",
    2: "discovery/propose_teal.py",
    3: "discovery/propose_stripe.py",
    4: "discovery/propose_color.py",
}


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
    if round_id == 4:
        if (
            not isinstance(settings, list)
            or not all(type(v) is int for v in settings)
            or settings not in ([1, 0], [0, 55], [1, 55], [2, 55], [1, 80])
        ):
            raise ValueError("Unapproved color settings")
    elif round_id == 1:
        if type(settings) is not int or not 14 <= settings <= 32:
            raise ValueError("Unapproved height")
    elif (
        not isinstance(settings, list)
        or len(settings) != 2
        or not all(type(v) is int for v in settings)
        or settings[0] not in ((14, 20, 26, 29) if round_id == 2 else (20, 23, 26, 29))
        or settings[1] not in ((0, 10) if round_id == 2 else (55, 85))
    ):
        raise ValueError("Unapproved teal settings")
    return settings


def candidate(mm, gap_px=None, *, support_pct=None):
    if support_pct is not None:
        if gap_px != 10 or support_pct not in (55, 85) or mm not in (20, 23, 26, 29):
            raise ValueError("Invalid stripe parameters")
        family = 3
        edits = {"TEAL_MM": (26, mm), "SUPPORT_PCT": (55, support_pct)}
    elif gap_px is not None:
        family = 2
        edits = {"TEAL_MM": (20, mm), "GAP_PX": (10, gap_px)}
    else:
        family = 1
        edits = {"PLANE_MM": (20, mm)}
    source = (ROOT / TEMPLATES[family]).read_bytes()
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


def measure(output, name, policy, seeds, workers):
    folder = output / name
    folder.mkdir()
    path = folder / "policy.py"
    path.write_bytes(policy.source)
    frozen = FrozenPolicy.load(path, policy.sha256)
    cases = [(frozen, seed, folder / str(seed)) for seed in seeds]
    if workers == 1:
        trials = [rollout(*case) for case in cases]
    else:
        # Each rendering context and policy sandbox belongs to its own process.
        with multiprocessing.get_context("spawn").Pool(workers) as pool:
            trials = pool.starmap(rollout, cases, chunksize=1)
    quality = rank(trials)
    print(name, quality, flush=True)
    return dict(
        version=name,
        rank=quality,
        source_bytes=len(frozen.source),
        sha256=frozen.sha256,
        success_rate=quality[0] / len(seeds),
        wilson95=wilson(quality[0], len(seeds)),
        trials=trials,
    )


def run(output, round_id=1):
    if round_id == 4:
        from discovery.round4 import search

        return search(output)
    if command("git", "status", "--porcelain"):
        raise RuntimeError("Commit the experiment inputs first")
    started = time.monotonic()
    seeds = EXPANDED if round_id == 3 else SEEDS
    workers = 4 if round_id == 3 else 1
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
        hypothesis={
            1: "Changing RGB back-projection height can improve pickup alignment and sorting.",
            2: "Rejecting trim and joining aligned teal regions across a stripe can improve block pickup without changing vial handling.",
            3: "Column-wise white gap votes can recover separated teal regions whose bounding boxes overlap.",
        }[round_id],
        budget=dict(
            rounds=ROUNDS,
            public_seeds=seeds,
            max_steps=MAX_STEPS,
            workers=workers,
            paired_comparisons=int(round_id == 3),
        ),
        limitations="Paired development scenes only. No recovery, baseline, held-out or physical runs. Token and per-worker peak memory data unavailable.",
        iterations=[],
    )
    history = []
    output.mkdir(parents=True, exist_ok=False)
    if round_id == 3:
        previous = candidate(26, 10)
        if previous.sha256 != R2_SHA256:
            raise ValueError("R2 winner no longer matches archived hash")
        report["comparison"] = dict(
            measure(output, "r2-v2", previous, seeds, workers), plane_mm=26, gap_px=10
        )
        (output / "comparison.json").write_text(
            json.dumps(report["comparison"], indent=2) + "\n"
        )
    for index in range(ROUNDS):
        settings = propose(history, round_id)
        mm, gap = (settings, None) if round_id == 1 else settings
        support = None
        if round_id == 3:
            support, gap = gap, 10
        policy = candidate(mm, gap, support_pct=support)
        row = measure(output, f"v{index}", policy, seeds, workers)
        history.append((settings, row["rank"]))
        row.update(
            plane_mm=mm,
            gap_px=gap,
            support_pct=support,
            change_mm=mm - report["iterations"][-1]["plane_mm"] if index else None,
        )
        report["iterations"].append(row)
        report["selected"] = max(report["iterations"], key=lambda row: row["rank"])[
            "version"
        ]
        report["wall_s"] = time.monotonic() - started
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--round", type=int, choices=(1, 2, 3, 4), default=1)
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id or args.run_id in ("", ".", ".."):
        parser.error("Use a new directory name under results/development")
    run(ROOT / "results/development" / args.run_id, args.round)
