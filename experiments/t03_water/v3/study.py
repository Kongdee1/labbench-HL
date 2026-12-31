"""Run the public T03 development search, or replay the frozen validation plan."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
from statistics import mean

from labbench import (
    gravimetry,
    water_crosscheck,
    water_gate,
    water_response,
    water_station,
)
from labbench.water_crosscheck import CrossStation, NOMINAL, SINGLE, STRESS

HERE = Path(__file__).resolve().parent
DEV = NOMINAL + SINGLE
ALL = DEV + STRESS
LIMITS = (1000, 3000, 6000, 15000)
SOURCES = [
    Path(m.__file__)
    for m in (gravimetry, water_station, water_response, water_crosscheck, water_gate)
] + [Path(__file__), HERE / "PROTOCOL.md"]


def hashes(files):
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in files}


def write_json(file, data):
    (HERE / file).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def assess(run):
    frames = run["frames"]
    start, end = frames[0], frames[-1]
    pre = None
    for f in frames:
        if (
            sum(
                f[k]
                for k in ("water", "tool", "flight", "inside", "rim", "lost", "waste")
            )
            != start["water"]
        ):
            raise ArithmeticError("Water missing in replay")
        if pre is None and f["recovered"]:
            pre = f["inside"] + f["recovered"]
    upper = run["task"]["target_ug"] + run["task"]["tolerance_ug"]
    return dict(
        profile=run["scenario"],
        seed=run["seed"],
        rule=run["rule"],
        limit_ug=run["limit_ug"],
        passed=int(not run["failures"]),
        decision=run["decision"],
        failures="|".join(run["failures"]),
        false_accept=int(run["decision"] == "candidate" and bool(run["failures"])),
        false_recovery=int(pre is not None and pre <= upper),
        pre_recovery_ug=pre,
        corrections=len(run["corrections"]),
        recovered_ug=end["recovered"],
        waste_ug=end["waste"],
        taken_ug=start["water"] - end["water"],
        rim_ug=end["rim"],
        first_ug=run["first"],
        main_ug=end["reading"],
        reference_ug=end["reference"],
        error_ug=end["inside"] - run["task"]["target_ug"],
        time_s=run["simulation_s"],
        tau_s=run["tau_s"],
        gain=run["gain"],
        film_ug=run["film_ug"],
    )


def collect(path, profiles, seeds, limits):
    rows = [
        assess(CrossStation(p, s, limit).run())
        for p in profiles
        for s in seeds
        for limit in limits
    ]
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def rank(rows, limit):
    subset = [r for r in rows if r["limit_ug"] == limit]
    return (
        sum(r["false_accept"] + r["false_recovery"] for r in subset),
        -sum(r["passed"] for r in subset if r["profile"] in NOMINAL),
        sum(
            bool(r["corrections"] or r["recovered_ug"])
            for r in subset
            if r["profile"] in SINGLE
        ),
        limit,
    )


def develop():
    path = HERE / "development.csv"
    rows = collect(path, DEV, range(4), (None, *LIMITS))
    winner = min(LIMITS, key=lambda threshold: rank(rows, threshold))
    write_json(
        "freeze.json",
        dict(
            seeds=list(range(4)),
            trials=len(rows),
            limit_ug=winner,
            scores=[rank(rows, threshold) for threshold in (None, *LIMITS)],
            python=platform.python_version(),
            dependencies={k: version(k) for k in ("mujoco", "numpy")},
            sha256=hashes(SOURCES + [path]),
        ),
    )


def frozen():
    cfg = json.loads((HERE / "freeze.json").read_text())
    if hashes(SOURCES + [HERE / "development.csv"]) != cfg["sha256"]:
        raise RuntimeError("Changed fixture, policy, protocol or development results")
    with (HERE / "development.csv").open() as file:
        rows = [
            dict(
                r,
                **{
                    k: int(r[k]) if r[k] else None
                    for k in (
                        "passed",
                        "false_accept",
                        "false_recovery",
                        "limit_ug",
                        "corrections",
                        "recovered_ug",
                    )
                },
            )
            for r in csv.DictReader(file)
        ]
    if cfg["limit_ug"] != min(LIMITS, key=lambda threshold: rank(rows, threshold)):
        raise RuntimeError("Selection does not match development ranking")
    return cfg["limit_ug"]


def summarize(rows):
    return dict(
        n=len(rows),
        passed=sum(r["passed"] for r in rows),
        accepted_in_error=sum(r["false_accept"] for r in rows),
        recovered_in_error=sum(r["false_recovery"] for r in rows),
        recovered=sum(bool(r["recovered_ug"]) for r in rows),
        adjusted=sum(bool(r["recovered_ug"] or r["corrections"]) for r in rows),
        mae_mg=round(mean(abs(r["error_ug"]) for r in rows) / 1000, 3),
        seconds=round(mean(r["time_s"] for r in rows), 3),
    )


def validate():
    limit = frozen()
    path = HERE / "validation.csv"
    seeds = range(100, 112)
    rows = collect(path, ALL, seeds, (None, limit))
    summary = {
        p: {
            rule: summarize(
                [r for r in rows if r["profile"] == p and r["rule"] == rule]
            )
            for rule in "CD"
        }
        for p in ALL
    }
    selected = [r for r in rows if r["rule"] == "D"]
    checks = dict(
        complete=len({(r["profile"], r["rule"], r["seed"]) for r in rows})
        == len(rows)
        == 312,
        nominal=all(summary[p]["D"]["passed"] == 12 for p in NOMINAL),
        recovery=summary["over"]["D"]["recovered"] == 12,
        biased=all(
            not (r["false_accept"] or r["false_recovery"])
            for r in selected
            if r["profile"] in ("bias", "false_over")
        ),
        level=all(
            r["decision"] == "level" and r["taken_ug"] == 0
            for r in selected
            if r["profile"] in ("low", "missing")
        ),
        rim=all(
            r["decision"] == "inspect" and r["rim_ug"] > 0 and not r["passed"]
            for r in selected
            if r["profile"] == "rim"
        ),
    )
    write_json(
        "validation.json",
        dict(
            seeds=list(seeds),
            trials=len(rows),
            limit_ug=limit,
            checks=checks,
            summary=summary,
            sha256=hashes([HERE / "freeze.json", path] + SOURCES),
            python=platform.python_version(),
            dependencies={k: version(k) for k in ("mujoco", "numpy")},
        ),
    )
    if not all(checks.values()):
        raise RuntimeError(checks)


def replay():
    limit = frozen()
    profiles = (
        "false_over",
        "over",
        *(p for p in ALL if p not in ("over", "false_over")),
    )
    runs = [
        CrossStation(p, 42, threshold).run()
        for p in profiles
        for threshold in (limit, None)
    ]
    trace = HERE / "traces.json"
    trace.write_text(json.dumps(runs, separators=(",", ":"), allow_nan=False))
    write_json(
        "examples.json",
        dict(
            sha256=hashes([trace, HERE / "freeze.json"]), rows=list(map(assess, runs))
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("develop", "validate", "replay"))
    {"develop": develop, "validate": validate, "replay": replay}[
        parser.parse_args().phase
    ]()
