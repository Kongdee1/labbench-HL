"""Re-run the R5 validation under the Linux sandbox. Same policy, scenes, score.

Nothing in validation/t01 or validation/t01_r5 is modified or re-frozen: this is
a separate record, approved by the repository owner on 2027-01-01, and it pins
those files' hashes as well, so a run also proves they are unchanged.

    python -m validation.t01_linux.freeze      # once, on this host
    python -m validation.t01_linux.run <run_id>
"""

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

from benchmark.isolation import FrozenPolicy
from benchmark.isolation_linux import isolated_for
from benchmark.record import RecordedCell
from benchmark.runner import replay
from benchmark.t01 import MAX_STEPS, VERSION, T01Evaluator
from labbench.task import T01

from validation.t01.vision import sha
from validation.t01.run import TICK, calibration, git
from validation.t01_r5.vision import perturb

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLAN = json.loads((HERE / "protocol.json").read_text())
FILES = ["validation/t01_linux/" + f for f in ("freeze.json", "protocol.json", "run.py")]


def lock():
    path = HERE / "freeze.json"
    if not path.exists():
        raise RuntimeError("No record yet. Run python -m validation.t01_linux.freeze")
    return json.loads(path.read_text())


def frozen(record=None):
    """Same checks as R5, over this record, plus the Linux sandbox files."""
    record = record or lock()
    if record["version"] != VERSION or record.get("sandbox") != "linux":
        raise ValueError("Wrong scorer or sandbox")
    for path, digest in record["infrastructure_sha256"].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError(f"Changed infrastructure: {path}")
    report = (ROOT / record["source_report"]).read_bytes()
    selection = (ROOT / record["selection"]).read_bytes()
    source = git("show", record["source_commit"] + ":" + record["policy"])
    chosen = json.loads(selection)
    if not (
        sha(report) == record["report_sha256"]
        and sha(selection) == record["selection_sha256"]
        and json.loads(report)["selection"] == chosen
        and record["selected"] == chosen["version"] == "v1"
        and source == (ROOT / record["policy"]).read_bytes()
        and sha(source) == record["policy_sha256"] == chosen["sha256"]
        and len(source) == record["policy_bytes"]
    ):
        raise ValueError("Frozen policy mismatch")
    seeds = PLAN["seeds"]
    if len(seeds) != 18 or len(set(seeds)) != 18 or not all(2**31 <= s < 2**32 for s in seeds):
        raise ValueError("Wrong or repeated validation seed")
    return FrozenPolicy(source)


def episode(job):
    """The R5 episode, with the sandbox chosen by platform instead of macOS only."""
    root, arm, seed, view = job
    policy = FrozenPolicy.load(root / "policy.py", lock()["policy_sha256"])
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
            with isolated_for(policy) as act:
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
    if sys.platform != "linux":
        raise RuntimeError("This record is for the Linux sandbox")
    if git("status", "--porcelain", "--", *FILES):
        raise RuntimeError("Commit validation inputs first")
    record = lock()
    policy = frozen(record)
    deps = subprocess.check_output(
        [sys.executable, "-m", "pip", "list", "--format=freeze"], text=True
    ).splitlines()
    if (deps, platform.python_version(), platform.platform()) != (
        record["dependencies"],
        record["python"],
        record["platform"],
    ):
        raise RuntimeError("Runtime differs from the frozen environment")
    root.mkdir(parents=True, exist_ok=False)
    snapshot = root / "policy.py"
    snapshot.write_bytes(policy.source)
    snapshot.chmod(0o444)
    started = time.monotonic()
    report = dict(
        commit=git("rev-parse", "HEAD").decode().strip(),
        started_utc=datetime.now(timezone.utc).isoformat(),
        lock=record,
        plan=PLAN,
        inputs_sha256={f: sha((ROOT / f).read_bytes()) for f in FILES},
        hypothesis="The same frozen policy and scenes should score the same under the Linux sandbox as under the macOS one.",
        changes="None to the policy, physics, scenes or score. The sandbox is namespaces, Landlock and seccomp instead of the macOS profile.",
        limitations="Needs a working offscreen GL context. Compares against the R5 report; it does not re-run the macOS arm.",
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
