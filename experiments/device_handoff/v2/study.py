"""Paired archived replay, fresh H1 controls and H2 concurrent trials."""

import gzip
import json
from math import ceil
from pathlib import Path
import platform
import secrets
import sqlite3
import sys
from tempfile import TemporaryDirectory

from ...capabilities.v2.station import ROOT, wire
from ...capabilities.v3 import run as c3
from ..v1 import study as old
from .batch import workers, SCENES
from .judge import review, baseline

HERE = Path(__file__).resolve().parent
LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"


def inputs():
    old.main("verify")
    paths = [
        *sorted(HERE.glob("*.py")),
        HERE / "PROTOCOL.md",
        ROOT / "tests/test_shared_reader.py",
        old.LOCK,
        old.START,
        *[old.HERE / p / "report.json" for p in ("development", "validation")],
    ]
    return {str(f.relative_to(ROOT)): c3.sha(f.read_bytes()) for f in paths}


def clean():
    if c3.git("status", "--porcelain", "--", str(HERE), *inputs()):
        raise ValueError("uncommitted sources")
    return c3.git("rev-parse", "HEAD")


def paired(phase):
    groups = {}
    with gzip.open(old.HERE / phase / "records.jsonl.gz") as source:
        for line in source:
            record = json.loads(line)
            r = record["row"]
            settings = {k: r[k] for k in ("seed", "target", "multiplier", "fault")}
            groups.setdefault(r["seed"], []).append((settings, baseline(record)))
    samples = list(groups.values())
    for width in (2, 4) if phase == "development" else (2, 3, 4):
        for column in range(8):
            for i in range(0, len(samples), width):
                yield "regular", [s[column] for s in samples[i : i + width]]
    for i in range(0, len(samples), 4):
        for k in range(16):
            yield (
                "mixed",
                [s[8 + (k + j) % 16] for j, s in enumerate(samples[i : i + 4])],
            )


def work(start, similar):
    return [
        dict(seed=start + i, target=200 if similar else goal, multiplier=2)
        for i, goal in enumerate((150, 200, 350, 420))
    ]


def control(step, orders):
    with TemporaryDirectory() as tmp, old.connected(tmp) as port:
        store = old.Store(tmp)
        return [baseline(old.execute(step, port, store, s)[2]) for s in orders]


def stats(batches):
    cases = [r for b in batches for r in b["rows"]]
    waits = sorted(r["wait"] for r in cases if r["wait"] is not None)
    return dict(
        batches=len(batches),
        orders=len(cases),
        failed_batches=sum(not b["ok"] for b in batches),
        h1_closed=sum(r["baseline_closed"] for r in cases),
        closed=sum(r["closed"] for r in cases),
        blocked=sum(r["stop"] == "blocked" for r in cases),
        held=sum(r["stop"] not in ("", "blocked") for r in cases),
        starts=sum(r["starts"] for r in cases),
        peak=max(b["peak"] for b in batches),
        p50=waits[ceil(0.50 * len(waits)) - 1] if waits else None,
        p95=waits[ceil(0.95 * len(waits)) - 1] if waits else None,
        serial=sum(b["serial"] for b in batches),
        makespan=sum(b["makespan"] for b in batches),
    )


def study(phase, start, count, commit, replay):
    folder = HERE / phase
    batches = []
    fresh = []
    with workers() as (play, step):

        def test(group, orders, refs, scene="clean"):
            with TemporaryDirectory() as tmp:
                jobs = play(Path(tmp) / "cell", orders, scene)
                batch = review(jobs, refs)
                batch.update(group=group, batch=len(batches) + 1, width=len(jobs))
                batches.append(batch)

        for group, pairs in paired(phase):
            orders, refs = zip(*pairs)
            test(group, orders, refs)
        for block in range(count):
            orders = work(start + 4 * block, block % 2 == 0)
            refs = control(step, orders)
            fresh.extend(refs)
            for scene in SCENES:
                test("fresh", orders, refs, scene)
    totals = {}
    for b in batches:
        key = b["group"] + str(b["width"]) if b["group"] != "fresh" else b["scene"]
        totals.setdefault(key, []).append(b)
    scores = {k: stats(v) for k, v in totals.items()}
    files = {}

    def save(name, data):
        files[name] = c3.artifact(folder / name, data, replay)

    save(
        "batches.jsonl.gz",
        gzip.compress(b"".join(wire(b) + b"\n" for b in batches), mtime=0),
    )
    save(
        "controls.jsonl.gz",
        gzip.compress(b"".join(wire(b) + b"\n" for b in fresh), mtime=0),
    )
    save(
        "orders.csv",
        c3.csv_bytes(
            dict(batch=b["batch"], group=b["group"], scene=b["scene"], **r)
            for b in batches
            for r in b["rows"]
        ),
    )
    save("scores.csv", c3.csv_bytes(dict(group=k, **v) for k, v in scores.items()))
    failures = [(b["batch"], b["issues"]) for b in batches if not b["ok"]]
    report = dict(
        phase=phase,
        source=commit,
        python=platform.python_version(),
        sqlite=sqlite3.sqlite_version,
        start=start,
        count=count,
        files=dict(files),
        failures=failures,
        policy=old.snapshot()["policy"],
        overall=stats(batches),
        faster=all(
            v["makespan"] < v["serial"]
            for k, v in scores.items()
            if k.startswith("regular")
        ),
    )
    save("report.json", c3.document(report))
    print(phase, report["overall"], failures[:3], flush=True)


def verify(phase):
    report = c3.load(HERE / phase / "report.json")
    for name, value in report["files"].items():
        if c3.sha((HERE / phase / name).read_bytes()) != value:
            raise ValueError(name)
    return report


def main(mode):
    src = inputs()
    if mode == "development" and not LOCK.exists():
        return study(mode, 63000, 2, clean(), False)
    dev = verify("development")
    if mode == "freeze":
        return c3.artifact(
            LOCK, c3.document(dict(files=src, source=clean(), development=dev)), False
        )
    lock = c3.load(LOCK)
    if src != lock["files"] or dev != lock["development"]:
        raise ValueError("freeze changed")
    if mode == "validate":
        d = dict(
            start=4300000000 + secrets.randbelow(100000000),
            source=clean(),
            freeze=c3.sha(LOCK.read_bytes()),
        )
        c3.artifact(START, c3.document(d), False)
    elif mode not in ("audit", "verify"):
        raise ValueError(mode)
    d = c3.load(START)
    if d["freeze"] != c3.sha(LOCK.read_bytes()):
        raise ValueError("freeze")
    if mode == "audit":
        study("development", 63000, 2, dev["source"], True)
    if mode != "verify":
        study("validation", d["start"], 12, d["source"], mode == "audit")
    record = verify("validation")
    if (record["start"], record["source"], record["count"]) != (
        d["start"],
        d["source"],
        12,
    ):
        raise ValueError("validation identity")


if __name__ == "__main__":
    main(sys.argv[1])
