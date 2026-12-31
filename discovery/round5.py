"""T01 fifth development round. Search first, freeze, then run paired panels."""

import argparse
import csv
import gzip
import json
import multiprocessing
import platform
import subprocess
import sys
import tempfile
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
from validation.t01.run import LOCK, PLAN as VALIDATION, TICK, frozen, git
from validation.t01.vision import calibrate, sha
from .round4 import FILES as R4_FILES, PLAN as R4, camera
from .run import ROOT, EXPANDED, command, rank
from .verify_round4 import teal_areas

PLAN = json.loads((ROOT / "discovery/round5.json").read_text())
TEMPLATE = "policies/t01_inner.py"
PROPOSER = "discovery/propose_inner.py"
ARCHIVE = ROOT / "experiments/t01_dev/r4"
FILES = (
    *R4_FILES,
    TEMPLATE,
    PROPOSER,
    "discovery/round5.py",
    "discovery/round5.json",
    "discovery/verify_round4.py",
    "discovery/ROUND5.md",
    "policies/t01_stripe.py",
    "experiments/t01_dev/r4/episodes.csv",
    "experiments/t01_dev/r4/selection.json",
    "experiments/t01_dev/r4/report.json",
)
OPTIONS = (35, 55, 75, 90)


def baseline():
    original = frozen()
    report = json.loads((ARCHIVE / "report.json").read_text())
    selection = json.loads((ARCHIVE / "selection.json").read_text())
    digest = "37ec5be01f9e40d765cb46d9eef539aec214601b89bbc05fc84db3b57fafec52"
    path = "policies/t01_color.py"
    prior = FrozenPolicy(git("show", report["commit"] + ":" + path))
    if (
        original.source != (ROOT / LOCK["policy"]).read_bytes()
        or prior.source != (ROOT / path).read_bytes()
        or prior.sha256 != digest
        or report["lock"] != LOCK
        or selection != report["selection"]
        or selection["sha256"] != digest
        or report["comparison"]["r4"]["sha256"] != digest
        or report["inputs_sha256"]
        != {f: sha((ROOT / f).read_bytes()) for f in R4_FILES}
    ):
        raise ValueError("Changed R3/R4 policy or experiment inputs")
    return prior


def check_split(plan):
    groups = [plan[k] for k in ("search_pool", "comparison", "challenge_pool")]
    seeds = sum(groups, [])
    previous = set(EXPANDED) | set(
        R4["search"] + R4["comparison"] + VALIDATION["seeds"]
    )
    if (
        list(map(len, groups)) != [128, 12, 128]
        or len(set(seeds)) != len(seeds)
        or previous.intersection(seeds)
        or not all(type(s) is int and 2**27 <= s < 2**28 for s in seeds)
    ):
        raise ValueError("Expected disjoint fresh samples")


def propose(history):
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
        result = subprocess.run(
            [sys.executable, "-IB", "-c", bootstrap],
            cwd=empty,
            env={},
            input=json.dumps([(ROOT / PROPOSER).read_text(), history]),
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
    value = json.loads(result.stdout)
    if value in [v for v, _ in history]:
        raise ValueError("Repeated proposal")
    return value


def candidate(value):
    source = (ROOT / TEMPLATE).read_bytes()
    key = b"INNER_PCT = 55\n"
    if type(value) is not int or value not in OPTIONS or source.count(key) != 1:
        raise ValueError("Unapproved inner stripe threshold")
    return FrozenPolicy(source.replace(key, f"INNER_PCT = {value}\n".encode()))


def inspect_view(seed):
    with RecordedCell() as cell:
        cell.reset(seed=seed)
        for _ in range(TICK):
            obs = cell.step(Action())
        view = calibrate(obs.rgb, 0)
        view["areas"] = teal_areas(obs.rgb, view["bounds"], True)
        return view


def sample(pool, phase):
    # Select only by clean image connectivity, before running either policy.
    if phase == "comparison":
        seeds = PLAN[phase]
        return seeds, dict(zip(map(str, seeds), pool.map(inspect_view, seeds)))
    need = {1: 2, 2: 2} if phase == "search" else {1: 3}
    draws = PLAN[phase + "_pool"]
    chosen, views = [], {}
    for start in range(0, len(draws), PLAN["workers"]):
        batch = draws[start : start + PLAN["workers"]]
        for seed, view in zip(batch, pool.map(inspect_view, batch)):
            views[str(seed)] = view
            count = len(view["areas"])
            if need.get(count, 0):
                need[count] -= 1
                chosen.append(seed)
        if not any(need.values()):
            return chosen, views
    raise ValueError("Sampling pool exhausted")


def regressions():
    with (ARCHIVE / "episodes.csv").open() as stream:
        return [
            (r["arm"], int(r["seed"]))
            for r in csv.DictReader(stream)
            if r["version"] == "r4" and r["success"] == "0"
        ]


def episode(job):
    root, digest, arm, seed, view = job
    policy = FrozenPolicy.load(root / "policy.py", digest)
    dest = root / arm / str(seed)
    dest.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    actions, feedback, frames, latency = [], [], [], []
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


def cases(seeds, phase):
    arms = PLAN["arms"] + ([] if phase == "search" else PLAN["additional"])
    return [(a, s) for a in arms for s in seeds]


def measure(pool, folder, policy, jobs, views):
    folder.mkdir(parents=True, exist_ok=False)
    snapshot = folder / "policy.py"
    snapshot.write_bytes(policy.source)
    snapshot.chmod(0o444)
    rows = pool.map(
        episode,
        [(folder, policy.sha256, a, s, views[str(s)]) for a, s in jobs],
        chunksize=1,
    )
    ranks = {
        a: rank([r for r in rows if r["arm"] == a])
        for a in dict.fromkeys(a for a, s in jobs)
    }
    print(folder.parent.name, folder.name, ranks, flush=True)
    return dict(
        sha256=policy.sha256,
        source_bytes=len(policy.source),
        ranks=ranks,
        rank=rank(rows),
        trials=rows,
    )


def snapshot():
    return {p: sha((ROOT / p).read_bytes()) for p in FILES}


def run(output):
    check_split(PLAN)
    if command("git", "status", "--porcelain", "--", *FILES):
        raise RuntimeError("Commit experiment inputs first")
    prior = baseline()
    deps = command(sys.executable, "-m", "pip", "list", "--format=freeze").splitlines()
    if (deps, platform.python_version(), platform.platform()) != (
        LOCK["dependencies"],
        LOCK["python"],
        LOCK["platform"],
    ):
        raise RuntimeError("Runtime differs from the previous experiment")
    output.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    report = dict(
        commit=command("git", "rev-parse", "HEAD"),
        started_utc=datetime.now(timezone.utc).isoformat(),
        version=VERSION,
        max_steps=MAX_STEPS,
        plan=PLAN,
        lock=LOCK,
        baseline=prior.sha256,
        inputs_sha256=snapshot(),
        views={},
        samples={},
        search=[],
        panels={},
        hypothesis="Internal white gaps recover connected striped blocks without displacing paired detections.",
        changes="Only single-component visual fallback varies. Same motions, projection, scoring and sandbox.",
        limitations="Synthetic development only. Targeted panels separate. No recovery, physical run, token or memory telemetry.",
    )

    def save():
        report["wall_s"] = time.monotonic() - start
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")

    def prepare(phase):
        seeds, views = sample(pool, phase)
        report["samples"][phase] = seeds
        report["views"][phase] = views
        save()
        print(phase, len(views), "calibrated", len(seeds), "selected", flush=True)
        return cases(seeds, phase), views

    with multiprocessing.get_context("spawn").Pool(PLAN["workers"]) as pool:
        jobs, views = prepare("search")
        history = []
        for i in range(PLAN["versions"]):
            value = propose(history)
            name = f"v{i}"
            row = measure(pool, output / "search" / name, candidate(value), jobs, views)
            history.append((value, row["rank"]))
            report["search"].append(dict(row, name=name, inner_pct=value))
            save()
        winner = max(report["search"], key=lambda row: row["rank"])
        best = FrozenPolicy.load(
            output / "search" / winner["name"] / "policy.py", winner["sha256"]
        )
        choice = dict(
            version=winner["name"],
            sha256=best.sha256,
            inner_pct=winner["inner_pct"],
            selected_utc=datetime.now(timezone.utc).isoformat(),
        )
        (output / "selection.json").write_text(json.dumps(choice, indent=2) + "\n")
        print("Selected", choice, flush=True)
        report["selection"] = choice
        save()
        for phase in ("comparison", "challenge", "regression"):
            policies = {"r4": prior, "r5": best}
            if phase == "regression":
                jobs = regressions()
                seeds = list(dict.fromkeys(s for _, s in jobs))
                views = dict(zip(map(str, seeds), pool.map(inspect_view, seeds)))
                report["samples"][phase] = seeds
                report["views"][phase] = views
                policies = {"r5": best}
            else:
                jobs, views = prepare(phase)
            results = report["panels"][phase] = {}
            for name, policy in policies.items():
                results[name] = measure(
                    pool, output / phase / name, policy, jobs, views
                )
                save()
    if prior != baseline() or snapshot() != report["inputs_sha256"]:
        raise RuntimeError("Inputs changed during experiment")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    args = parser.parse_args()
    if args.run_id in ("", ".", "..") or Path(args.run_id).name != args.run_id:
        parser.error("Choose a new directory name")
    run(ROOT / "results/development" / args.run_id)
