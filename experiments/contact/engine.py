"""Public development and frozen validation. Never accept a hidden split."""

import argparse
import csv
import gzip
import hashlib
import json
import platform
import secrets
import socket
import struct
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import numpy as np
from labbench.api import Action
from .cells import Grip, Dock, GROUPS, LIMITS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODES = {"grip": ("once", "vision", "retry"), "dock": ("once", "search")}
TRACE = "step x y z gap qx qy qz ql qr fx fy fz fl fr progress_m error good attempts contact".split()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def sources(kind):
    paths = [
        "labbench/" + n
        for n in (
            "api.py",
            "sim.py",
            "scene.py",
            "workcell.xml",
            "task.py",
            "development.toml",
        )
    ]
    paths += ["benchmark/worker.py", "configs/requirements-macos-arm64.txt"]
    paths += [
        "experiments/contact/" + n
        for n in (
            "cells.py",
            "worker.py",
            "engine.py",
            "STANDARD.md",
            "EXTRA.md",
            kind + ".py",
        )
    ]
    return {name: digest((ROOT / name).read_bytes()) for name in paths}


def policy(kind, mode):
    raw = (HERE / (kind + ".py")).read_bytes()
    return b"MODE = " + repr(mode).encode() + b"\n" + raw


EXTRA_MODES = ("gap", "retry")


def hashes(kind):
    return {
        "task": kind,
        "files": sources(kind),
        "programs": {
            m: dict(sha256=digest(policy(kind, m)), bytes=len(policy(kind, m)))
            for m in (*MODES[kind], *(("gap",) if kind == "grip" else ()))
        },
    }


@contextmanager
def sandbox(source):
    with tempfile.TemporaryDirectory() as work:
        parent, child = socket.socketpair()
        with (
            parent,
            child,
            subprocess.Popen(
                [sys.executable, "-IB", str(HERE / "worker.py")],
                stdin=child,
                cwd=work,
                stdout=subprocess.DEVNULL,
                env={},
                close_fds=True,
            ) as proc,
        ):
            child.close()
            try:
                parent.settimeout(15)
                if parent.recv(1) != b"R":
                    raise RuntimeError("Sandbox setup failed")
                parent.settimeout(3)
                parent.sendall(struct.pack("!I", len(source)) + source)
                with parent.makefile("rb") as reader:
                    yield parent, reader
            finally:
                proc.kill()


def episode(cell, channel):
    sock, reader = channel
    sock.sendall(struct.pack("!2d", *(cell.cue or (0.0, 0.0))))
    while True:
        typ = reader.read(1)
        if typ == b"E":
            return
        if typ == b"P":
            img = cell.photo()
            sock.sendall(b"N" if img is None else b"I" + img.tobytes())
            continue
        if typ != b"M":
            raise ConnectionError("Invalid controller output")
        command = Action(*struct.unpack("!4d", reader.read(32)))
        try:
            s = cell.apply(command)
        except ValueError:
            cell.fail("invalid_action")
        if cell.fault or cell.steps >= LIMITS[cell.kind][0]:
            sock.sendall(b"E")
            return
        sock.sendall(b"S" + struct.pack("!11d", s.time_s, *s.joints_m, *s.forces_n))


class BlindFirst(Grip):
    """Additional paired challenge, unchanged referee."""

    def photo(self):
        if not self.photos:
            self.photos.append(None)
            return None
        return super().photo()


def batch(job):
    kind, mode, src, cases, out, blind = job
    fixture = BlindFirst if blind else (Grip if kind == "grip" else Dock)
    rows = []
    with sandbox(src) as channel:
        for seed, group in cases:
            with fixture(seed, group) as cell:
                episode(cell, channel)
                path = out / mode / f"{seed}.csv.gz"
                with gzip.open(path, "wt", newline="") as f:
                    w = csv.writer(f, lineterminator="\n")
                    w.writerow(TRACE)
                    w.writerows(cell.trace)
                rows.append(
                    dict(
                        mode=mode,
                        **cell.result(),
                        cue=cell.cue,
                        frames=[
                            digest(p.tobytes()) if p is not None else None
                            for p in cell.photos
                        ],
                        trace_sha256=digest(gzip.decompress(path.read_bytes())),
                    )
                )
    return rows


def evaluate(kind, out, stage, n, modes, workers, blind=False):
    strata = GROUPS[kind][:2] if blind else GROUPS[kind]
    if blind:
        modes = EXTRA_MODES
    snapshot = hashes(kind)
    if stage == "validation":
        frozen = json.loads((HERE / kind / "freeze.json").read_text())
        if frozen != snapshot:
            raise ValueError("Frozen files changed")
    out.mkdir(parents=True, exist_ok=False)
    root = secrets.randbits(64) if stage == "validation" else 101
    rng = np.random.default_rng(root)
    ids = rng.choice(2**31 - 1, size=n * len(strata), replace=False)
    if stage == "validation":
        ids += 2**33 if blind else 2**32
    cases = [
        (int(seed), group)
        for group, arr in zip(strata, ids.reshape(len(strata), n))
        for seed in arr
    ]
    manifest = dict(
        **snapshot,
        stage=stage,
        blind=blind,
        root=root,
        cases=cases,
        commit=git("rev-parse", "HEAD"),
        dirty=bool(git("status", "--porcelain")),
        platform=platform.platform(),
        python=platform.python_version(),
        start_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        workers=workers,
        dependencies=subprocess.check_output(
            [sys.executable, "-m", "pip", "list", "--format=freeze"], text=True
        ).splitlines(),
    )
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    jobs = []
    for mode in modes:
        src = policy(kind, mode)
        if digest(src) != snapshot["programs"][mode]["sha256"]:
            raise ValueError("Policy changed")
        (out / mode).mkdir()
        for i in range(0, len(cases), 12):
            jobs.append((kind, mode, src, cases[i : i + 12], out, blind))
    t = time.monotonic()
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for group in pool.map(batch, jobs):
            rows.extend(group)
    if hashes(kind) != snapshot:
        raise RuntimeError("Source changed during evaluation")
    with (out / "scores.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    summary = {}
    for mode in modes:
        sets = [
            [r for r in rows if r["mode"] == mode and r["group"] == g] for g in strata
        ]
        summary[mode] = [
            dict(
                success=sum(r["success"] for r in s),
                n=len(s),
                violations=sum(r["reason"] not in ("ok", "incomplete") for r in s),
                recovered=sum(r["retry"] * r["success"] for r in s),
                mean_s=sum(r["seconds"] for r in s) / len(s),
            )
            for s in sets
        ]
    summary["wall_time_s"] = time.monotonic() - t
    if stage == "validation" and not blind:
        groups = summary[modes[-1]]
        summary["pass"] = (
            all(x["success"] >= 61 and not x["violations"] for x in groups)
            and sum(x["success"] for x in groups) >= 189
            and groups[-1]["success"] > summary["once"][-1]["success"]
        )
    print(summary, flush=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=MODES)
    p.add_argument("stage", choices=("dev", "freeze", "validation"))
    p.add_argument("out", type=Path, nargs="?")
    p.add_argument("--per-group", type=int, default=6)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--blind", action="store_true")
    a = p.parse_args()
    if a.blind and (a.task != "grip" or a.stage == "freeze"):
        p.error("blind diagnostic applies only to grip runs")
    if a.stage == "freeze":
        dst = HERE / a.task / "freeze.json"
        dst.parent.mkdir(exist_ok=True)
        with dst.open("x") as f:
            f.write(json.dumps(hashes(a.task), indent=2) + "\n")
        return
    if not a.out:
        p.error("new output directory needed")
    n = 64 if a.stage == "validation" else a.per_group
    if a.stage == "dev" and not 0 < 3 * n * len(MODES[a.task]) <= 240:
        p.error("development budget exceeded")
    evaluate(a.task, a.out, a.stage, n, MODES[a.task], a.jobs, a.blind)


if __name__ == "__main__":
    main()
