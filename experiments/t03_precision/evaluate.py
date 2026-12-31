"""Run once in order: freeze, draw, test. Reproduction takes an empty output path."""

from concurrent.futures import ProcessPoolExecutor
from functools import partial
from importlib import import_module
from pathlib import Path
from statistics import mean
import argparse
import csv
import gzip
import hashlib
import json
import platform
import secrets
import subprocess
import time
import numpy as np

from baseline import fixed
from develop import digest
from plant import GROUPS, FAULTS, sample, trial

HERE = Path(__file__).resolve().parent
N = 5000
M = 200
P = ("p65", "p80", "p95", "p100")
A = ("a1", "a2", "a3", "a4")


def write(path, record):
    with path.open("x") as f:
        json.dump(record, f, indent=2)
        f.write("\n")


def fingerprints():
    paths = [HERE / "PROTOCOL.md", HERE.parents[1] / "labbench/gravimetry.py"]
    paths += list(
        HERE / p
        for p in ("plant.py", "evaluate.py", "develop.py", "panel.py", "baseline.py")
    )
    paths += [HERE / (a + ".py") for a in A]
    paths += sorted((HERE / "development").glob("*.*"))
    return {str(p.relative_to(HERE.parents[1])): digest(p) for p in paths}


def rank(name):
    with (HERE / f"development/{name}.csv").open() as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 600:
        raise ValueError(name)
    return [
        -sum(int(r["ok"]) for r in rows),
        sum(int(r["false_accept"]) for r in rows),
        mean(abs(int(r["error"])) for r in rows),
        mean(float(r["time"]) for r in rows),
    ]


def freeze():
    scores = {n: rank(n) for n in ("once", *P, *A)}
    winner = min(A, key=scores.get)
    write(
        HERE / "freeze.json",
        dict(
            source=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=HERE, text=True
            ).strip(),
            scores=scores,
            adaptive=winner,
            proportional=min(P, key=scores.get),
            bytes={
                p.name: p.stat().st_size
                for p in [HERE / "panel.py", HERE / (winner + ".py")]
            },
            python=platform.python_version(),
            numpy=np.__version__,
            platform=platform.platform(),
            sha256=fingerprints(),
        ),
    )


def frozen():
    cfg = json.loads((HERE / "freeze.json").read_text())
    if cfg["sha256"] != fingerprints():
        raise ValueError("source or development archive changed")
    return cfg


def draw():
    frozen()
    write(
        HERE / "manifest.json",
        dict(
            root=secrets.token_hex(16),
            freeze=digest(HERE / "freeze.json"),
            trials=N,
            diagnostic=M,
            groups=GROUPS,
            faults=FAULTS,
        ),
    )


def scene_at(root, group, index):
    fault = group in FAULTS
    label = f"{root}:{group}:{index}"
    high = int.from_bytes(hashlib.sha256(label.encode()).digest()[:16], "big")
    seed = ((1 << 128) | high) << 16
    return sample("water" if fault else group, seed, True, group if fault else "")


def policies(cfg):
    return dict(
        once=fixed,
        proportional=partial(fixed, fraction=int(cfg["proportional"][1:]) / 100),
        adaptive=import_module(cfg["adaptive"]).control,
    )


def batch(job):
    root, group, start, size, cfg = job
    arms = policies(cfg)
    rows = []
    for index in range(start, start + size):
        scene = scene_at(root, group, index)
        for name, policy in arms.items():
            if group in FAULTS and name != "adaptive":
                continue
            result = trial(scene, policy)
            rows.append(
                dict(
                    group=group,
                    index=index,
                    target=scene.target,
                    water=int(scene.water),
                    arm=name,
                    **result,
                )
            )
    return rows


def evaluate(path, jobs):
    cfg = frozen()
    manifest = json.loads((HERE / "manifest.json").read_text())
    if digest(HERE / "freeze.json") != manifest["freeze"]:
        raise ValueError("invalid manifest")
    path.mkdir(exist_ok=False)
    begin = time.monotonic()
    with ProcessPoolExecutor(max_workers=jobs) as workers:
        for file, groups, n in [("test", GROUPS, N), ("faults", FAULTS, M)]:
            plan = [
                (manifest["root"], g, i, 100, cfg)
                for g in groups
                for i in range(0, n, 100)
            ]
            count = 0
            digest_rows = hashlib.sha256()
            with gzip.open(path / (file + ".csv.gz"), "xt", newline="") as f:
                for block in workers.map(batch, plan):
                    if not count:
                        writer = csv.DictWriter(
                            f, fieldnames=list(block[0]), lineterminator="\n"
                        )
                        writer.writeheader()
                    writer.writerows(block)
                    count += len(block)
                    digest_rows.update(
                        json.dumps(block, separators=(",", ":")).encode()
                    )
            print(file, count, round(time.monotonic() - begin, 2), flush=True)
            write(
                path / (file + ".json"),
                dict(
                    rows=count,
                    ordered_sha256=digest_rows.hexdigest(),
                    manifest=digest(HERE / "manifest.json"),
                    jobs=jobs,
                    python=platform.python_version(),
                    numpy=np.__version__,
                    wall_s=round(time.monotonic() - begin, 3),
                ),
            )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["freeze", "draw", "test"])
    ap.add_argument("--out", type=Path, default=HERE / "archive")
    ap.add_argument("--jobs", type=int, default=6)
    args = ap.parse_args()
    if args.command == "freeze":
        freeze()
    elif args.command == "draw":
        draw()
    else:
        evaluate(args.out, args.jobs)
