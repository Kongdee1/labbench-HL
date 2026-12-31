"""Independent clean-only search within R5. Preserve the first experiment intact."""

import argparse
import json
import multiprocessing
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .round5 import (
    FILES,
    LOCK,
    MAX_STEPS,
    PLAN as FIRST,
    ROOT,
    VERSION,
    FrozenPolicy,
    baseline,
    candidate,
    command,
    inspect_view,
    measure,
    propose,
    regressions,
    sha,
)

PLAN = json.loads((ROOT / "discovery/round5_clean.json").read_text())
INPUTS = (
    *FILES,
    "discovery/round5_clean.py",
    "discovery/round5_clean.json",
    "discovery/ROUND5_CLEAN.md",
)


def check_split(plan):
    keys = ("search_pool", "comparison", "challenge_pool")
    draws = sum((plan[key] for key in keys), [])
    if (
        [len(plan[k]) for k in keys] != [256, 12, 128]
        or len(set(draws)) != 396
        or any(type(s) is not int or not 2**28 <= s < 2**29 for s in draws)
        or any(set(draws).intersection(FIRST[k]) for k in keys)
    ):
        raise ValueError("Expected entirely new development pools")


def snapshot():
    return {p: sha((ROOT / p).read_bytes()) for p in INPUTS}


def sample(pool, phase):
    if phase in ("comparison", "regression"):
        seeds = (
            PLAN["comparison"]
            if phase == "comparison"
            else list(dict.fromkeys(s for _, s in regressions()))
        )
        return seeds, dict(zip(map(str, seeds), pool.map(inspect_view, seeds)))
    quota = 12 if phase == "search" else 3
    seeds, views = [], {}
    draws = PLAN[phase + "_pool"]
    for start in range(0, len(draws), PLAN["workers"]):
        batch = draws[start : start + PLAN["workers"]]
        for seed, view in zip(batch, pool.map(inspect_view, batch)):
            views[str(seed)] = view
            if len(view["areas"]) == 1:
                seeds.append(seed)
        if len(seeds) >= quota:
            return seeds[:quota], views
    raise ValueError("Sampling pool exhausted")


def run(output):
    check_split(PLAN)
    if command("git", "status", "--porcelain", "--", *INPUTS):
        raise RuntimeError("Commit experiment inputs first")
    prior = baseline()
    if (
        command(sys.executable, "-m", "pip", "list", "--format=freeze").splitlines()
        != LOCK["dependencies"]
        or platform.python_version() != LOCK["python"]
        or platform.platform() != LOCK["platform"]
    ):
        raise RuntimeError("Changed runtime")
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
        hypothesis="More distinct clean joined shapes during search can discriminate between equally ranked stripe thresholds.",
        changes="New draws. Optimize on twelve clean joined shapes. Same candidate space, optimizer, ranking, scoring and motion.",
        limitations="Separate follow-up development experiment. No validation, recovery, physical run, memory or token telemetry.",
    )

    def save():
        report["wall_s"] = time.monotonic() - start
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")

    with multiprocessing.get_context("spawn").Pool(PLAN["workers"]) as pool:
        for phase in ("search", "comparison", "challenge", "regression"):
            seeds, views = sample(pool, phase)
            report["samples"][phase] = seeds
            report["views"][phase] = views
            print(phase, len(views), "calibrated", len(seeds), "selected", flush=True)
            save()
            if phase == "search":
                history = []
                for i in range(PLAN["versions"]):
                    name = f"v{i}"
                    value = propose(history)
                    row = measure(
                        pool,
                        output / phase / name,
                        candidate(value),
                        [("clean", s) for s in seeds],
                        views,
                    )
                    report["search"].append(dict(row, name=name, inner_pct=value))
                    history.append((value, row["rank"]))
                    save()
                winner = max(report["search"], key=lambda row: row["rank"])
                best = FrozenPolicy.load(
                    output / phase / winner["name"] / "policy.py", winner["sha256"]
                )
                choice = dict(
                    version=winner["name"],
                    sha256=best.sha256,
                    inner_pct=winner["inner_pct"],
                    selected_utc=datetime.now(timezone.utc).isoformat(),
                )
                (output / "selection.json").write_text(
                    json.dumps(choice, indent=2) + "\n"
                )
                report["selection"] = choice
                print("Selected", choice, flush=True)
                save()
                continue
            results = report["panels"][phase] = {}
            if phase == "regression":
                jobs = regressions()
                policies = {"r5": best}
            else:
                jobs = [
                    (a, s) for a in PLAN["arms"] + PLAN["additional"] for s in seeds
                ]
                policies = {"r4": prior, "r5": best}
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
