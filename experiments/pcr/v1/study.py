"""Versioned digital kit trials. Freeze before new public timing and optical perturbations."""

from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
import gzip
import io
import json
from pathlib import Path
import platform
import secrets
import sys
import numpy as np
import mujoco as mj
from PIL import Image
from ...capabilities.v3 import run as c3
from ...mobile_order.v4 import study as mo4
from . import optics
from .ledger import SOURCE, ROOT
from .trial import Trial, CASES
from .audit import audit

HERE = Path(__file__).resolve().parent
DEV = 91700
LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"


def sources():
    with redirect_stdout(io.StringIO()):
        mo4.main("verify")
    paths = sorted(HERE.glob("*.py")) + [
        SOURCE,
        optics.GUIDE,
        HERE / "PROTOCOL.md",
        mo4.LOCK,
        mo4.START,
        ROOT / "tests/test_pcr01.py",
        ROOT / "scripts/pcr01_reference.py",
    ]
    return {str(p.relative_to(ROOT)): c3.sha(p.read_bytes()) for p in paths}


def trial(task):
    seed, scene, record = task
    job = Trial(seed, scene, record)
    result = job.play()
    result["checks"] = audit(result, job.pixels)
    evidence = {}
    if record:
        evidence[scene + ".npz"] = mo4.replay(job.w)
    if job.pixels is not None:
        stream = io.BytesIO()
        Image.fromarray(job.pixels).save(stream, format="PNG")
        path = f"gel-{seed}-{scene}.png"
        evidence[path] = stream.getvalue()
        result["image"] = path
    return result, evidence


def evaluate(phase, start, count, source, policy, replay=False):
    folder = HERE / phase
    files = {}

    def save(filename, data):
        files[filename] = c3.artifact(folder / filename, data, replay)

    jobs = [
        (seed, scene, seed == start)
        for seed in range(start, start + count)
        for scene in CASES
    ]
    rows = []
    with ProcessPoolExecutor(max_workers=6) as pool:
        for r, proof in pool.map(trial, jobs):
            for filename, blob in proof.items():
                save(filename, blob)
            rows.append(r)
            print(
                r["seed"],
                r["scene"],
                r["status"],
                r["seconds"],
                r["checks"],
                flush=True,
            )
    save(
        "trials.jsonl.gz",
        gzip.compress(b"".join(c3.wire(r) + b"\n" for r in rows), mtime=0),
    )
    save(
        "summary.csv",
        c3.csv_bytes(
            dict(
                seed=r["seed"],
                scene=r["scene"],
                status=r["status"],
                seconds=r["seconds"],
                motions=len(r["moves"]),
                tips=len(r["tally"]["entries"]),
                min_mm=r["min_mm"],
                max_mm=r["max_mm"],
                run=r["run"],
                receipt=r["receipt"],
                issues=" ".join(r["checks"]),
            )
            for r in rows
        ),
    )
    save(
        "transfers.csv",
        c3.csv_bytes(
            dict(seed=r["seed"], scene=r["scene"], **event)
            for r in rows
            for event in r["tally"]["entries"]
        ),
    )
    summary = dict(
        trials=len(rows),
        failed=sum(bool(r["checks"]) for r in rows),
        closed=sum(r["status"] == "closed" for r in rows),
        held=sum(r["status"] != "closed" for r in rows),
        steps=sum(r["steps"] for r in rows),
        moves=sum(len(r["moves"]) for r in rows),
        min_mm=min(r["min_mm"] for r in rows),
        max_mm=max(r["max_mm"] for r in rows),
        wrist_reads=sum(sum(e["event"] == "scan" for e in r["events"]) for r in rows),
    )
    report = dict(
        phase=phase,
        source=source,
        policy=policy,
        seed=start,
        count=count,
        dt_s=mo4.DT,
        max_steps=mo4.BUDGET,
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mj.__version__,
        files=dict(files),
        summary=summary,
    )
    save("report.json", c3.document(report))
    print(summary)


def verify(phase, policy):
    folder = HERE / phase
    data = c3.load(folder / "report.json")
    if data["policy"] != policy:
        raise ValueError("changed inputs")
    for name, sha in data["files"].items():
        if c3.sha((folder / name).read_bytes()) != sha:
            raise ValueError(name)
    with gzip.open(folder / "trials.jsonl.gz") as stream:
        rows = [json.loads(s) for s in stream]
    expected = [
        (n, c) for n in range(data["seed"], data["seed"] + data["count"]) for c in CASES
    ]
    if [(r["seed"], r["scene"]) for r in rows] != expected:
        raise ValueError("matrix")
    for r in rows:
        pixels = None
        if r.get("image"):
            with Image.open(folder / r["image"]) as f:
                pixels = np.asarray(f)
        if audit(r, pixels) != r["checks"] or r["checks"]:
            raise ValueError((r["scene"], r["checks"]))
    return data


def main(mode):
    files = sources()
    policy = c3.sha(c3.wire(files))

    def clean():
        if c3.git("status", "--porcelain", "--", str(HERE), *files):
            raise ValueError("commit study inputs first")
        return c3.git("rev-parse", "HEAD")

    if mode == "development" and not LOCK.exists():
        return evaluate(mode, DEV, 1, clean(), policy)
    dev = verify("development", policy)
    if mode == "freeze":
        c3.artifact(
            LOCK,
            c3.document(
                dict(source=clean(), files=files, policy=policy, development=dev)
            ),
            False,
        )
        return
    lock = c3.load(LOCK)
    if (lock["files"], lock["policy"], lock["development"]) != (files, policy, dev):
        raise ValueError("freeze")
    stamp = c3.sha(LOCK.read_bytes())
    if mode == "validate":
        c3.artifact(
            START,
            c3.document(
                dict(
                    source=clean(),
                    seed=5200000000 + secrets.randbelow(100000000),
                    freeze=stamp,
                )
            ),
            False,
        )
    elif mode not in ("verify", "audit"):
        raise ValueError(mode)
    begin = c3.load(START)
    if begin["freeze"] != stamp:
        raise ValueError("lock")
    if mode == "audit":
        evaluate("development", DEV, 1, dev["source"], policy, True)
    if mode != "verify":
        evaluate(
            "validation", begin["seed"], 3, begin["source"], policy, mode == "audit"
        )
    result = verify("validation", policy)
    if (result["source"], result["count"], result["seed"]) != (
        begin["source"],
        3,
        begin["seed"],
    ):
        raise ValueError("origin")
    print(result["summary"])


if __name__ == "__main__":
    main(sys.argv[1])
