"""Paired public runs for both v2 fixtures. No hidden-evaluation paths."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
import io
from itertools import groupby
import json
from pathlib import Path
import platform
import secrets
import subprocess
import sys
import time

import numpy as np

from ..engine import (
    TRACE,
    HERE as BASE,
    ROOT,
    digest,
    episode,
    git,
    policy,
    sandbox,
    sources,
)
from .fixtures import GROUPS, fixture

HERE = Path(__file__).parent
PRIMARY = {"grip": 4, "dock": 5}


def source(task, version):
    if version == "v1":
        return policy(task, "retry" if task == "grip" else "search")
    return (HERE / f"{task}.py").read_bytes()


def fingerprint(task):
    files = sources(task)
    for path in ("PROTOCOL.md", "run.py", "fixtures.py", task + ".py"):
        file = HERE / path
        files[str(file.relative_to(ROOT))] = digest(file.read_bytes())
    programs = {
        v: {"bytes": len(source(task, v)), "sha256": digest(source(task, v))}
        for v in ("v1", "v2")
    }
    prior = json.loads((BASE / task / "freeze.json").read_text())
    if programs["v1"] != prior["programs"]["retry" if task == "grip" else "search"]:
        raise ValueError("Baseline changed")
    return dict(task=task, files=files, programs=programs)


def trial(cell, channel):
    episode(cell, channel)
    if cell.kind == "grip":
        cell.proof()
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(TRACE)
    w.writerows(cell.trace)
    moves = [[len(list(seq)), *a] for a, seq in groupby(t[1:5] for t in cell.trace)]
    row = dict(
        **cell.result(),
        raised=int(cell.raised),
        frames=[digest(f.tobytes()) if f is not None else None for f in cell.photos],
        trace_sha256=digest(buf.getvalue().encode()),
    )
    return row, moves


def batch(job):
    task, version, program, cases = job
    rows = []
    with sandbox(program) as channel:
        for seed, group in cases:
            with fixture(task, seed, group) as cell:
                row, moves = trial(cell, channel)
                rows.append((dict(version=version, **row), moves))
    return rows


def summarize(rows, task):
    output = {}
    for v in ("v1", "v2"):
        output[v] = {}
        for group in GROUPS[task]:
            data = [r for r in rows if r["version"] == v and r["group"] == group]
            if not data:
                continue
            n = len(data)
            output[v][group] = dict(
                n=n,
                ok=sum(r["success"] for r in data),
                violations=sum(r["reason"] not in ("ok", "incomplete") for r in data),
                drop=sum(r["reason"] == "drop" for r in data),
                mean_s=round(sum(r["seconds"] for r in data) / n, 3),
                retries=sum(r["retry"] for r in data),
            )
    return output


def verdict(stats, task):
    groups = GROUPS[task][: PRIMARY[task]]
    last = groups[-1]
    cases = [stats["v2"][g] for g in groups]
    required = 0.98 if task == "grip" else 314 / 320
    return (
        all(x["ok"] >= 0.95 * x["n"] and not x["violations"] for x in cases)
        and sum(x["ok"] for x in cases) >= required * sum(x["n"] for x in cases)
        and stats["v2"][last]["ok"] >= stats["v1"][last]["ok"]
        and (task != "grip" or stats["v2"]["blackout"]["drop"] == 0)
    )


def scenes(task, stage, n):
    validation = stage == "validate"
    root = secrets.randbits(64) if validation else 218
    rng = np.random.default_rng(root)
    size = 64 if validation else n
    base = 2**37 if validation else 2**35
    ids = rng.choice(2**31 - 1, size=size * 6, replace=False) + base
    cases = []
    for i, g in enumerate(GROUPS[task]):
        start = 0 if task == "dock" else i * size
        if g == "blackout":
            start += size
        count = 2 * size if g == "blind" else size // 2 if g == "blackout" else size
        cases.extend((int(j), g) for j in ids[start : start + count])
    return root, cases


def execute(task, stage, out, n, workers, solo):
    frozen = fingerprint(task)
    pin = HERE / task / "freeze.json"
    if stage == "freeze":
        pin.parent.mkdir(exist_ok=True)
        with pin.open("x") as f:
            json.dump(frozen, f, indent=2)
            f.write("\n")
        return
    if stage == "validate":
        if (
            solo
            or json.loads(pin.read_text()) != frozen
            or git("status", "--porcelain")
        ):
            raise RuntimeError("Require clean tree, paired run and frozen sources")
    root, cases = scenes(task, stage, n)
    versions = ("v2",) if solo else ("v1", "v2")
    if stage == "dev" and len(versions) * len(cases) > 480:
        raise ValueError("Development limit")
    out.mkdir(parents=True, exist_ok=False)
    manifest = dict(
        **frozen,
        stage=stage,
        root=root,
        cases=cases,
        versions=versions,
        start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        platform=platform.platform(),
        python=sys.version,
        commit=git("rev-parse", "HEAD"),
        dirty=bool(git("status", "--porcelain")),
        jobs=workers,
        deps=subprocess.check_output(
            [sys.executable, "-m", "pip", "list", "--format=freeze"], text=True
        ).splitlines(),
    )
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    jobs = []
    for v in versions:
        src = source(task, v)
        if digest(src) != frozen["programs"][v]["sha256"]:
            raise ValueError("Source mismatch")
        jobs.extend((task, v, src, cases[i : i + 12]) for i in range(0, len(cases), 12))
    t = time.monotonic()
    rows = []
    actions = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for group in pool.map(batch, jobs):
            for row, moves in group:
                rows.append(row)
                actions[key(row)] = moves
    if fingerprint(task) != frozen:
        raise RuntimeError("Changed source")
    with (out / "scores.csv").open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    (out / "actions.json.gz").write_bytes(
        gzip.compress(json.dumps(actions, separators=(",", ":")).encode(), mtime=0)
    )
    stats = summarize(rows, task)
    if stage == "validate":
        stats["passed"] = verdict(stats, task)
    stats["wall_s"] = round(time.monotonic() - t, 3)
    (out / "summary.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(stats, flush=True)


def key(r):
    return f"{r['version']}/{r['group']}/{r['seed']}"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=GROUPS)
    p.add_argument("stage", choices=("dev", "freeze", "validate"))
    p.add_argument("out", type=Path, nargs="?")
    p.add_argument("--jobs", type=int, default=5)
    p.add_argument("--size", type=int, default=8)
    p.add_argument("--solo", action="store_true")
    a = p.parse_args()
    if a.stage != "freeze" and not a.out or a.size < 2:
        p.error("Supply output path and positive sample size >=2")
    execute(a.task, a.stage, a.out, a.size, a.jobs, a.solo)
