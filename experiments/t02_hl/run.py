"""Run the preregistered, public T02-D experiment from the repository root."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
import io
from itertools import groupby
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

import numpy as np
from experiments.contact.engine import TRACE, ROOT, digest, episode, git, sandbox
from experiments.contact.v2.fixtures import DockV2, GROUPS

HERE = Path(__file__).resolve().parent
POLICIES = ROOT / "policies/t02_hl"
GROUP = GROUPS["dock"]
SIZES = {"dev": 13, "validation": 40, "final": 300}
DEV = ["h0", "b1", "b2", "b3", "b4", "h1", "h2", "h3", "h4"]
DEPS = [
    "labbench/" + f for f in
    ("api.py", "scene.py", "sim.py", "task.py", "development.toml", "workcell.xml")
] + [
    "experiments/contact/" + f for f in
    ("engine.py", "worker.py", "cells.py", "v2/fixtures.py")
] + ["benchmark/worker.py", "configs/requirements-macos-arm64.txt"]
FILES = DEPS + ["experiments/t02_hl/" + f for f in ("run.py", "tuning.json", "PROTOCOL.md")]


def write_json(path, data):
    with path.open("x") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False)
        fp.write("\n")


def checked(path):
    """Refuse any source not exactly committed."""
    content = path.read_bytes()
    if content != subprocess.check_output(
        ["git", "show", "HEAD:" + str(path.relative_to(ROOT))], cwd=ROOT
    ):
        raise ValueError(f"Uncommitted source: {path}")
    return content


def fingerprints(paths):
    return {p: digest(checked(ROOT / p)) for p in paths}


def source(name):
    if name not in DEV:
        raise ValueError(name)
    if name.startswith("h"):
        return checked(POLICIES / (name + ".py"))
    base = source("h0").decode()
    for k, v in json.loads(checked(HERE / "tuning.json"))[name].items():
        base, n = re.subn(rf"^{k} = [0-9.]+$", f"{k} = {v}", base, flags=re.M)
        if n != 1:
            raise ValueError(k)
    return base.encode()


def program(code):
    return dict(sha256=digest(code), bytes=len(code))


def draw(split, root):
    ids = np.random.default_rng(root).choice(2**31, SIZES[split], replace=False)
    return [int(x) + (1 << (41 + list(SIZES).index(split))) for x in ids]


def runtime():
    return dict(python=sys.version, platform=platform.platform(), dependencies=subprocess.check_output(
        [sys.executable, "-m", "pip", "list", "--format=freeze", "--disable-pip-version-check"],
        text=True).splitlines())


class Observed:
    """Pass through only the same measured packets that reach the sandbox."""
    def __init__(self, cell):
        self.cell = cell
        self.samples = []

    def __getattr__(self, name):
        return getattr(self.cell, name)

    def apply(self, action):
        obs = self.cell.apply(action)
        self.samples.append([*obs.joints_m[:3], *obs.forces_n[:3]])
        return obs


def trace_hash(cell):
    s = io.StringIO()
    writer = csv.writer(s, lineterminator="\n")
    writer.writerow(TRACE)
    writer.writerows(cell.trace)
    return digest(s.getvalue().encode())


def batch(job):
    version, code, cases, dev = job
    records = []
    with sandbox(code) as channel:
        for group, seed in cases:
            with DockV2(seed, group) as cell:
                view = Observed(cell) if dev else cell
                episode(view, channel)
                row = dict(version=version, **cell.result(), trace_sha256=trace_hash(cell))
                cmds = (t[1:5] for t in cell.trace)
                moves = [[sum(1 for _ in seq), *a] for a, seq in groupby(cmds)]
                records.append((row, moves, view.samples if dev and not row["success"] else []))
    return records


def key(row):
    return f"{row['version']}/{row['group']}/{row['seed']}"


def stats(rows):
    def score(rr):
        return dict(n=len(rr), ok=sum(r["success"] for r in rr),
                    violations=sum(r["reason"] not in ("ok", "incomplete") for r in rr),
                    steps=sum(r["steps"] for r in rr))
    return {g: score([r for r in rows if r["group"] == g]) for g in GROUP}


def execute(split, out, names, ids, workers, files, deps):
    codes = {name: source(name) for name in names}
    cases = [(g, seed) for g in GROUP for seed in ids]
    if len(set(ids)) != SIZES[split] or len(ids) != SIZES[split]:
        raise ValueError("Bad draw")
    out.mkdir(parents=True, exist_ok=False)
    manifest = dict(split=split, ids=ids, groups=GROUP, workers=workers, environment=deps,
                    commit=git("rev-parse", "HEAD"), files=files,
                    start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    programs={k: program(v) for k, v in codes.items()})
    write_json(out / "manifest.json", manifest)
    jobs = [(name, code, cases[i:i+12], split == "dev")
            for name, code in codes.items() for i in range(0, len(cases), 12)]
    started = time.monotonic()
    rows, actions, packets = [], {}, {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for j, records in enumerate(pool.map(batch, jobs)):
            for row, moves, feedback in records:
                rows.append(row)
                actions[key(row)] = moves
                if feedback:
                    packets[key(row)] = feedback
            if j % 20 == 19:
                print(split, j+1, "/", len(jobs), "batches", flush=True)
    if files != fingerprints(files) or any(source(k) != v for k,v in codes.items()):
        raise RuntimeError("Sources changed")
    if len(actions) != len(cases) * len(codes):
        raise RuntimeError("Missing or duplicate trial")
    with (out / "scores.csv").open("x", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for fn, data in (("actions", actions), ("failure_sensors", packets)):
        if data:
            raw = json.dumps(data, separators=(",", ":")).encode()
            (out / (fn + ".json.gz")).write_bytes(gzip.compress(raw, mtime=0))
    totals = {k: stats([r for r in rows if r["version"] == k]) for k in codes}
    write_json(out / "summary.json", dict(wall_s=round(time.monotonic()-started, 3), scores=totals))
    for k, result in totals.items():
        print(split, k, [v["ok"] for v in result.values()],
              "violations", sum(v["violations"] for v in result.values()), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=DEV + ["validation", "final"])
    p.add_argument("--out", type=Path)
    p.add_argument("--workers", type=int, choices=range(1,9), default=8)
    a = p.parse_args()
    if a.stage in DEV:
        execute("dev", a.out or HERE/"dev"/a.stage, [a.stage], draw("dev", 20261231),
                a.workers, fingerprints(FILES), runtime())
    else:
        from .seal import verify
        versions, ids, files, deps = verify(a.stage)
        execute(a.stage, a.out or HERE/a.stage, versions, ids, a.workers, files, deps)


if __name__ == "__main__":
    main()
