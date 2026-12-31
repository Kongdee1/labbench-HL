"""Pack repeated motor targets losslessly, then reconstruct and verify physical traces."""

import argparse
import csv
import gzip
import io
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from pathlib import Path
from shutil import copyfile

from .engine import HERE, TRACE, MODES, EXTRA_MODES, hashes, digest, Grip, Dock, Action


def pack(source, dest):
    dest.mkdir(exist_ok=False)
    for name in ("scores.csv", "summary.json", "manifest.json"):
        copyfile(source / name, dest / name)
    runs = {}
    with (source / "scores.csv").open() as f:
        for row in csv.DictReader(f):
            mode, seed = row["mode"], row["seed"]
            raw = gzip.decompress((source / mode / (seed + ".csv.gz")).read_bytes())
            if digest(raw) != row["trace_sha256"]:
                raise ValueError("Raw trace changed")
            commands = (r[1:5] for r in list(csv.reader(io.StringIO(raw.decode())))[1:])
            runs[mode + "/" + seed] = [
                [len(list(repeat)), *map(float, a)] for a, repeat in groupby(commands)
            ]
    (dest / "actions.json.gz").write_bytes(
        gzip.compress(json.dumps(runs, separators=(",", ":")).encode(), mtime=0)
    )


def replay(job):
    kind, record, moves = job
    seed = int(record["seed"])
    with (Grip if kind == "grip" else Dock)(seed, record["group"]) as cell:
        for n, *a in moves:
            for _ in range(n):
                cell.apply(Action(*a))
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(TRACE)
        w.writerows(cell.trace)
        if digest(buf.getvalue().encode()) != record["trace_sha256"]:
            raise ValueError(f"Trace mismatch {seed}")
        for k, v in cell.result().items():
            if ("" if v is None else str(v)) != record[k]:
                raise ValueError(f"Mismatch {seed} {k}")
        return 1


def verify(path, workers):
    meta = json.loads((path / "manifest.json").read_text())
    kind = meta["task"]
    if meta["stage"] != "validation" or meta["dirty"]:
        raise ValueError("Expected clean validation")
    pin = json.loads((HERE / kind / "freeze.json").read_text())
    if pin != hashes(kind) or any(meta[k] != v for k, v in pin.items()):
        raise ValueError("Freeze mismatch")
    modes = EXTRA_MODES if meta["blind"] else MODES[kind]
    with (path / "scores.csv").open() as f:
        records = list(csv.DictReader(f))
    cases = [(str(s), g) for s, g in meta["cases"]]
    keys = [(r["mode"], r["seed"], r["group"]) for r in records]
    if keys != [(m, s, g) for m in modes for s, g in cases] or len(set(cases)) != len(
        cases
    ):
        raise ValueError("Pairing mismatch")
    actions = json.loads(gzip.decompress((path / "actions.json.gz").read_bytes()))
    jobs = [(kind, r, actions[r["mode"] + "/" + r["seed"]]) for r in records]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        count = sum(pool.map(replay, jobs, chunksize=5))
    print(path, count, "full traces verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path)
    p.add_argument("--pack-from", type=Path)
    p.add_argument("--jobs", type=int, default=5)
    args = p.parse_args()
    if args.pack_from:
        pack(args.pack_from, args.path)
    verify(args.path, args.jobs)
