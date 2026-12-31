"""Fixed validation only. No optimizer, selection or final evaluation access."""

import argparse
import gzip
import json
import multiprocessing
import platform
import subprocess
import sys
import time
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from benchmark.isolation import FrozenPolicy, isolated
from benchmark.record import RecordedCell
from benchmark.runner import replay
from benchmark.t01 import MAX_STEPS, VERSION, T01Evaluator
from labbench.api import Action
from labbench.task import T01

from .vision import calibrate, perturb, sha

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCK = json.loads((HERE / "freeze.json").read_text())
PLAN = json.loads((HERE / "protocol.json").read_text())
TICK = 15


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def frozen():
    """Materialize only the git object named in the pre-validation lock."""
    if LOCK["version"] != VERSION:
        raise ValueError("Wrong scorer")
    for path, digest in LOCK["infrastructure_sha256"].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError(f"Changed infrastructure: {path}")
    original = (ROOT / LOCK["source_report"]).read_bytes()
    if sha(original) != LOCK["report_sha256"]:
        raise ValueError("Development archive mismatch")
    report = json.loads(original)
    row = next(v for v in report["iterations"] if v["version"] == report["selected"])
    source = git("show", LOCK["source_commit"] + ":" + LOCK["policy"])
    if not (
        sha(source) == LOCK["policy_sha256"] == row["sha256"]
        and len(source) == LOCK["policy_bytes"]
        and report["selected"] == LOCK["selected"]
    ):
        raise ValueError("Frozen policy mismatch")
    seeds = PLAN["seeds"]
    if len(set(seeds)) != 12 or set(seeds) & set(report["budget"]["public_seeds"]):
        raise ValueError("Repeated or development seed")
    return FrozenPolicy(source)


def calibration(pair):
    index, seed = pair
    with RecordedCell() as cell:
        cell.reset(seed=seed)
        for _ in range(TICK):
            obs = cell.step(Action())
        return calibrate(obs.rgb, index)


def episode(job):
    root, arm, seed, view = job
    policy = FrozenPolicy.load(root / "policy.py", LOCK["policy_sha256"])
    dest = root / arm / str(seed)
    dest.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    actions, feedback, frames, latency, video = [], [], [], [], []
    abort = None
    image_hash = None
    with RecordedCell() as cell:
        obs = cell.reset(seed=seed)
        frames.append(cell.frame())
        try:
            with isolated(policy) as act:
                for step in range(MAX_STEPS):
                    rgb = perturb(obs.rgb, arm, view)
                    sensors = replace(obs, rgb=rgb)
                    if step == TICK:
                        if sha(obs.rgb) != view["clean_sha256"]:
                            raise ValueError("Mismatched paired camera frame")
                        image_hash = sha(rgb)
                        Image.fromarray(rgb).save(dest / "input.png")
                    if step % 10 == 0:
                        video.append(Image.fromarray(rgb).resize((320, 240)))
                    feedback.append((obs.joints_m, obs.forces_n, sha(rgb)))
                    tick = time.monotonic()
                    action = act(sensors)
                    latency.append(time.monotonic() - tick)
                    try:
                        obs = cell.step(action)
                    except ValueError:
                        actions.append(repr(action))
                        abort = "invalid_action"
                        break
                    frames.append(cell.frame())
                    actions.append(asdict(action))
        except TimeoutError:
            abort = "policy_timeout"
        except ConnectionError:
            abort = "policy_error"
    score = T01Evaluator().evaluate(T01, tuple(frames), abort=abort)
    elapsed = time.monotonic() - start
    trace = dest / "trace.json.gz"
    with gzip.open(trace, "wt", compresslevel=2) as stream:
        json.dump(
            dict(
                version=VERSION,
                track=PLAN["track"],
                arm=arm,
                seed=seed,
                policy_sha256=policy.sha256,
                frames=[asdict(f) for f in frames],
                actions=actions,
                joints_forces_rgb_sha256=feedback,
                latency_s=latency,
                abort=abort,
            ),
            stream,
            allow_nan=False,
        )
    if replay(trace) != score:
        raise RuntimeError("Replay mismatch")
    if video:
        video[0].save(
            dest / "overview.gif",
            save_all=True,
            append_images=video[1:],
            duration=200,
            loop=0,
            optimize=False,
        )
    row = dict(
        arm=arm,
        seed=seed,
        score=asdict(score),
        elapsed_s=elapsed,
        mean_latency_ms=1000 * sum(latency) / len(latency) if latency else None,
        input_sha256=image_hash,
        trace_sha256=sha(trace.read_bytes()),
    )
    (dest / "trial.json").write_text(json.dumps(row, indent=2) + "\n")
    return row


def run(root):
    files = [
        "validation/t01/" + f
        for f in ("freeze.json", "protocol.json", "run.py", "vision.py")
    ]
    if git("status", "--porcelain", "--", *files):
        raise RuntimeError("Commit validation inputs first")
    policy = frozen()
    deps = subprocess.check_output(
        [sys.executable, "-m", "pip", "list", "--format=freeze"], text=True
    ).splitlines()
    if (deps, platform.python_version(), platform.platform()) != (
        LOCK["dependencies"],
        LOCK["python"],
        LOCK["platform"],
    ):
        raise RuntimeError("Runtime differs from frozen development environment")
    root.mkdir(parents=True, exist_ok=False)
    snapshot = root / "policy.py"
    snapshot.write_bytes(policy.source)
    snapshot.chmod(0o444)
    started = time.monotonic()
    report = dict(
        commit=git("rev-parse", "HEAD").decode().strip(),
        started_utc=datetime.now(timezone.utc).isoformat(),
        lock=LOCK,
        plan=PLAN,
        inputs_sha256={f: sha((ROOT / f).read_bytes()) for f in files},
        hypothesis="Visual perturbations may prevent block localization or attract the gripper to a distractor.",
        changes="None to R3 v0, physics or score. New paired validation seeds and camera-only transformations.",
        limitations="Synthetic observations on 12 paired scenes. No recovery logic, hardware, final evaluation, token or peak-memory metrics.",
        max_steps=MAX_STEPS,
        trials=[],
    )
    with multiprocessing.get_context("spawn").Pool(PLAN["workers"]) as pool:
        views = pool.map(calibration, enumerate(PLAN["seeds"]))
        report["views"] = views
        (root / "calibration.json").write_text(json.dumps(views, indent=2) + "\n")
        for arm in PLAN["arms"]:
            jobs = [(root, arm, s, v) for s, v in zip(PLAN["seeds"], views)]
            rows = pool.map(episode, jobs, chunksize=1)
            report["trials"].extend(rows)
            report["wall_s"] = time.monotonic() - started
            (root / "report.json").write_text(json.dumps(report, indent=2) + "\n")
            print(arm, sum(t["score"]["success"] for t in rows), len(rows), flush=True)
    if frozen() != policy:
        raise RuntimeError("Freeze changed during validation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id or args.run_id in ("", ".", ".."):
        parser.error("Expected a new validation run name")
    run(ROOT / "results/validation" / args.run_id)
