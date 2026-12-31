"""Isolated detector search followed by a paired, non-selecting development panel."""

import gzip
import json
import multiprocessing
import platform
import sys
import time
from dataclasses import asdict, replace
from datetime import datetime, timezone

from PIL import Image

from benchmark.isolation import FrozenPolicy, isolated
from benchmark.record import RecordedCell
from benchmark.runner import replay
from benchmark.t01 import MAX_STEPS, VERSION, T01Evaluator
from labbench.task import T01
from validation.t01.run import LOCK, PLAN as OLD_VALIDATION, TICK, calibration, frozen
from validation.t01.vision import perturb, sha
from .run import ROOT, EXPANDED, command, rank, propose

PLAN = json.loads((ROOT / "discovery/round4.json").read_text())
TEMPLATE = "policies/t01_color.py"
FILES = (
    TEMPLATE,
    "discovery/round4.json",
    "discovery/round4.py",
    "discovery/run.py",
    "discovery/propose_color.py",
    "validation/t01/vision.py",
    "validation/t01/run.py",
    "validation/t01/freeze.json",
    "validation/t01/protocol.json",
)


def check_split(plan):
    seeds = plan["search"] + plan["comparison"]
    used = set(EXPANDED) | set(OLD_VALIDATION["seeds"])
    if (
        len(plan["search"]) != 4
        or len(plan["comparison"]) != 12
        or len(set(seeds)) != 16
        or used.intersection(seeds)
        or not all(2**26 <= s < 2**27 for s in seeds)
    ):
        raise ValueError("Expected disjoint, fresh development samples")


def candidate(settings):
    color, pair = settings
    source = (ROOT / TEMPLATE).read_bytes()
    for name, initial, value in (("COLOR_MODE", 1, color), ("PAIR_PCT", 55, pair)):
        key = f"{name} = {initial}\n".encode()
        if type(value) is not int or source.count(key) != 1:
            raise ValueError("Invalid template or parameter")
        source = source.replace(key, f"{name} = {value}\n".encode())
    return FrozenPolicy(source)


def camera(rgb, arm, view):
    if arm == "teal26_contrast35":
        rgb = perturb(rgb, "teal26", view)
        arm = "contrast35"
    return perturb(rgb, arm, view)


def episode(job):
    root, digest, arm, seed, view = job
    policy = FrozenPolicy.load(root / "policy.py", digest)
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
                    rgb = camera(obs.rgb, arm, view)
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


def measure(pool, folder, policy, seeds, arms, views):
    folder.mkdir(parents=True, exist_ok=False)
    snapshot = folder / "policy.py"
    snapshot.write_bytes(policy.source)
    snapshot.chmod(0o444)
    rows = []
    quality = {}
    for arm in arms:
        jobs = [(folder, policy.sha256, arm, seed, views[str(seed)]) for seed in seeds]
        trials = pool.map(episode, jobs, chunksize=1)
        quality[arm] = rank(trials)
        rows.extend(trials)
        print(folder.name, arm, quality[arm], flush=True)
    return dict(
        sha256=policy.sha256,
        source_bytes=len(policy.source),
        ranks=quality,
        rank=rank(rows),
        trials=rows,
    )


def search(output):
    check_split(PLAN)
    if command("git", "status", "--porcelain", "--", *FILES):
        raise RuntimeError("Commit R4 input files first")
    original = frozen()
    deps = command(sys.executable, "-m", "pip", "list", "--format=freeze").splitlines()
    if (deps, platform.python_version(), platform.platform()) != (
        LOCK["dependencies"],
        LOCK["python"],
        LOCK["platform"],
    ):
        raise RuntimeError("Runtime differs from R3")
    output.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    report = dict(
        commit=command("git", "rev-parse", "HEAD"),
        started_utc=datetime.now(timezone.utc).isoformat(),
        plan=PLAN,
        lock=LOCK,
        version=VERSION,
        inputs_sha256={f: sha((ROOT / f).read_bytes()) for f in FILES},
        hypothesis="Contrast normalization and stripe evidence can independently recover missed and misdirected pickups.",
        changes="Only detector and visual ranking vary. Same projection, movement and scoring.",
        limitations="Synthetic camera effects on development samples. No recovery, validation or hardware runs. No token or peak memory telemetry.",
        max_steps=MAX_STEPS,
        search=[],
        comparison={},
    )

    def save():
        report["wall_s"] = time.monotonic() - start
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")

    history = []
    with multiprocessing.get_context("spawn").Pool(PLAN["workers"]) as pool:
        # Even camera calibration for the second panel waits until selection.
        for phase in ("search", "comparison"):
            seeds = PLAN[phase]
            views = dict(zip(map(str, seeds), pool.map(calibration, enumerate(seeds))))
            report.setdefault("views", {}).update(views)
            if phase == "search":
                for i in range(PLAN["versions"]):
                    settings = propose(history, 4)
                    name = f"v{i}"
                    row = measure(
                        pool,
                        output / phase / name,
                        candidate(settings),
                        seeds,
                        PLAN["arms"],
                        views,
                    )
                    history.append((settings, row["ranks"]))
                    report["search"].append(dict(name=name, settings=settings, **row))
                    save()
                winner = max(report["search"], key=lambda r: r["rank"])
                best = FrozenPolicy.load(
                    output / phase / winner["name"] / "policy.py", winner["sha256"]
                )
                report["selected"] = winner["name"]
                choice = dict(
                    version=winner["name"],
                    sha256=best.sha256,
                    settings=winner["settings"],
                    selected_utc=datetime.now(timezone.utc).isoformat(),
                )
                (output / "selection.json").write_text(
                    json.dumps(choice, indent=2) + "\n"
                )
                report["selection"] = choice
                print("Selected", choice, flush=True)
                save()
            else:
                for name, policy in (("r3", original), ("r4", best)):
                    report["comparison"][name] = measure(
                        pool,
                        output / phase / name,
                        policy,
                        seeds,
                        PLAN["arms"] + PLAN["additional"],
                        views,
                    )
                    save()
    if frozen() != original or any(
        sha((ROOT / f).read_bytes()) != h for f, h in report["inputs_sha256"].items()
    ):
        raise RuntimeError("Experiment inputs changed")
