"""Regenerate all public validation physics from archived action runs."""

import argparse
import csv
import gzip
import io
import json
from concurrent.futures import ProcessPoolExecutor

from labbench.api import Action
from .run import (
    HERE,
    TRACE,
    GROUPS,
    key,
    digest,
    fingerprint,
    fixture,
    summarize,
    verdict,
)


def dataset(task):
    root = HERE / task / "validation"
    moves = json.loads(gzip.decompress((root / "actions.json.gz").read_bytes()))
    with (root / "scores.csv").open() as f:
        scores = list(csv.DictReader(f))
    return scores, moves


def replay(job):
    task, row, moves = job
    with fixture(task, int(row["seed"]), row["group"]) as cell:
        for n, *a in moves:
            target = Action(*a)
            for _ in range(n):
                cell.apply(target)
        stream = io.StringIO()
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(TRACE)
        w.writerows(cell.trace)
        if digest(stream.getvalue().encode()) != row["trace_sha256"]:
            raise ValueError("Trace mismatch: " + key(row))
        result = cell.result() | {"raised": int(cell.raised)}
        for name, value in result.items():
            if row[name] != ("" if value is None else str(value)):
                raise ValueError(f"{key(row)} {name}")
        return {"version": row["version"], **result}


def verify(task, workers):
    scores, moves = dataset(task)
    root = HERE / task / "validation"
    meta = json.loads((root / "manifest.json").read_text())
    summary = json.loads((root / "summary.json").read_text())
    pin = json.loads((root.parent / "freeze.json").read_text())
    if (
        meta["dirty"]
        or meta["stage"] != "validate"
        or pin != fingerprint(task)
        or any(meta[k] != v for k, v in pin.items())
    ):
        raise ValueError("Bad manifest or frozen hash")
    expected = [f"{v}/{g}/{s}" for v in ("v1", "v2") for s, g in meta["cases"]]
    if len(expected) != len(moves) or expected != [key(r) for r in scores]:
        raise ValueError("Pairing mismatch")
    for g in GROUPS[task]:
        if sum(sg == g for _, sg in meta["cases"]) != {
            "blackout": 32,
            "blind": 128,
        }.get(g, 64):
            raise ValueError("Invalid size")
    with ProcessPoolExecutor(max_workers=workers) as pool:
        checked = list(
            pool.map(replay, [(task, r, moves[key(r)]) for r in scores], chunksize=4)
        )
    stats = summarize(checked, task)
    if (
        any(stats[v] != summary[v] for v in ("v1", "v2"))
        or verdict(stats, task) != summary["passed"]
    ):
        raise ValueError("Summary mismatch")
    print(task, len(checked), "verified including verdict")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=GROUPS)
    p.add_argument("--jobs", type=int, default=5)
    args = p.parse_args()
    verify(args.task, args.jobs)
