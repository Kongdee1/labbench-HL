"""Write-once H1 public study. Freeze the existing policy and the entire harness."""

import gzip
import itertools
import math
from pathlib import Path
import platform
import secrets
import sqlite3
from statistics import mean
import sys
from tempfile import TemporaryDirectory

from ...capabilities.v2.jobs import ACTIONS
from ...capabilities.v2.station import ROOT, wire
from ...capabilities.v3 import run as c3
from ...capabilities.v3.channel import channel
from .audit import check, record
from .ports import connected, Store
from .workflow import Experiment, TARGETS, FAULTS

HERE = Path(__file__).resolve().parent
LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"
DEV = 61000


def matrix(seed):
    for target, multiplier in itertools.product(TARGETS, (1, 2)):
        yield dict(seed=seed, target=target, multiplier=multiplier)
    for fault in FAULTS:
        yield dict(seed=seed, fault=fault)


def execute(step, port, store, settings):
    trial = Experiment(step, port, store, **settings).run()
    audit = check(trial)
    row = record(trial, audit)
    return trial, row, dict(row=row, timeline=trial.timeline, **audit)


def optical(rows):
    valid = [r for r in rows if r["ok"] and r["closed"]]

    def avg(k):
        return mean(r[k] for r in valid) if valid else None

    errors = sorted(abs(r["error_ul"]) for r in valid)
    return dict(
        scheduled=len(rows),
        paired=len(valid),
        raw_mae=avg("raw_mae"),
        corrected_mae=avg("corrected_mae"),
        worse=sum(r["corrected_mae"] > r["raw_mae"] for r in valid),
        p95_ul=errors[math.ceil(0.95 * len(errors)) - 1] if errors else None,
    )


def summary(rows, coverage):
    normal = [r for r in rows if not r["fault"]]
    faults = [r for r in rows if r["fault"]]
    goals = []
    for target, multiplier in itertools.product(TARGETS, (1, 2)):
        group = [
            r for r in normal if (r["target"], r["multiplier"]) == (target, multiplier)
        ]
        goals.append(dict(target=target, multiplier=multiplier, **optical(group)))
    challenges = []
    for fault in FAULTS:
        group = [r for r in faults if r["fault"] == fault]
        challenges.append(
            dict(
                fault=fault,
                expected=group[0]["expected"] or "closed",
                orders=len(group),
                passed=sum(r["ok"] for r in group),
                closed=sum(r["closed"] for r in group),
                starts=sum(r["starts"] for r in group),
                returned=sum(r["returned"] for r in group),
            )
        )
    avg = optical(normal)
    return (
        dict(
            regular=avg,
            regular_ok=sum(r["ok"] for r in normal),
            challenges=len(faults),
            challenge_ok=sum(r["ok"] for r in faults),
            recovered=sum(r["closed"] for r in faults),
            coverage=len(coverage),
            engineering=all(r["ok"] for r in rows) and coverage == set(ACTIONS),
            optics=avg["paired"] == len(normal)
            and avg["corrected_mae"] < avg["raw_mae"] / 2
            and all(g["corrected_mae"] < g["raw_mae"] for g in goals),
            failures=[r["order"] for r in rows if not r["ok"]],
        ),
        goals,
        challenges,
    )


def snapshot():
    tuning = c3.frozen()
    files = [
        HERE / "PROTOCOL.md",
        *sorted(HERE.glob("*.py")),
        ROOT / "tests/test_device_handoff.py",
        c3.LOCK,
    ]
    return dict(
        policy=c3.load(c3.LOCK)["snapshot"]["policy"],
        tuning=tuning,
        files={
            str(path.relative_to(ROOT)): c3.sha(path.read_bytes()) for path in files
        },
    )


def committed():
    if c3.git("status", "--porcelain", "--", *snapshot()["files"], str(HERE)):
        raise ValueError("commit H1 sources first")
    return c3.git("rev-parse", "HEAD")


def run(phase, start, count, source, replay=False):
    folder = HERE / phase
    files = {}

    def save(name, raw):
        files[name] = c3.artifact(folder / name, raw, replay)

    rows = []
    coverage = set()
    data = bytearray()
    first = bytearray()
    with (
        TemporaryDirectory() as tmp,
        connected(tmp) as port,
        channel(c3.frozen()) as step,
    ):
        store = Store(tmp)
        for seed in range(start, start + count):
            for settings in matrix(seed):
                trial, row, result = execute(step, port, store, settings)
                rows.append(row)
                coverage.update(e["code"] for e in trial.timeline if e.get("ok"))
                data.extend(wire(result) + b"\n")
                if seed == start:
                    first.extend(
                        wire(
                            dict(
                                order=row["order"],
                                traces={k: b.trace for k, b in trial.benches.items()},
                            )
                        )
                        + b"\n"
                    )
    stats, goals, challenges = summary(rows, coverage)
    save("orders.csv", c3.csv_bytes(rows))
    save("profiles.csv", c3.csv_bytes(goals))
    save("challenges.csv", c3.csv_bytes(challenges))
    save("records.jsonl.gz", gzip.compress(bytes(data), mtime=0))
    save("examples.jsonl.gz", gzip.compress(bytes(first), mtime=0))
    report = dict(
        phase=phase,
        source=source,
        start=start,
        count=count,
        python=platform.python_version(),
        sqlite=sqlite3.sqlite_version,
        policy=snapshot()["policy"],
        files=dict(files),
        **stats,
    )
    save("report.json", c3.document(report))
    print(phase, stats, flush=True)


def verify(phase):
    folder = HERE / phase
    report = c3.load(folder / "report.json")
    for name, sha in report["files"].items():
        if c3.sha((folder / name).read_bytes()) != sha:
            raise ValueError(name)
    if report["policy"] != snapshot()["policy"] or report["phase"] != phase:
        raise ValueError("policy or phase changed")
    return report


def main(mode):
    if mode == "development":
        if LOCK.exists():
            raise FileExistsError(LOCK)
        run(mode, DEV, 4, committed())
        return
    dev = verify("development")
    stamp = dict(
        snapshot=snapshot(),
        development=c3.sha((HERE / "development/report.json").read_bytes()),
    )
    if mode == "freeze":
        c3.artifact(LOCK, c3.document(dict(source=committed(), **stamp)), False)
        return
    lock = c3.load(LOCK)
    if any(lock[k] != v for k, v in stamp.items()):
        raise ValueError("H1 inputs changed")
    if mode == "validate":
        start = dict(
            source=committed(),
            freeze=c3.sha(LOCK.read_bytes()),
            start=4100000000 + secrets.randbelow(100000000),
        )
        c3.artifact(START, c3.document(start), False)
    elif mode not in ("audit", "verify"):
        raise ValueError("development | freeze | validate | verify | audit")
    start = c3.load(START)
    if start["freeze"] != c3.sha(LOCK.read_bytes()):
        raise ValueError("different validation freeze")
    if mode == "audit":
        run("development", DEV, 4, dev["source"], True)
    if mode != "verify":
        run("validation", start["start"], 24, start["source"], mode == "audit")
    val = verify("validation")
    if (
        dev["start"] != DEV
        or dev["count"] != 4
        or val["start"] != start["start"]
        or val["count"] != 24
        or val["source"] != start["source"]
    ):
        raise ValueError("wrong budget")
    print("H1 inputs and artifacts verified")


if __name__ == "__main__":
    main(sys.argv[1])
