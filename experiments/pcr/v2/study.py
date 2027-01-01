"""Paired dry contact study. Archive once, replay every solver step on audit."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
import gzip
import io
import json
from pathlib import Path
import platform
import secrets
import sys

import mujoco as mj
import numpy as np
from PIL import Image
from ..v1 import study as base
from ..v1.study import DEV, ROOT, c3, mo4
from .cell import Cell, perturb
from .model import SOURCE, SPEC, SUB, DT
from .trial import ContactTrial
from .audit import audit, compare, probe_checks, FAULTS, SEQUENCE

HERE = Path(__file__).resolve().parent
LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"


def sources():
    with redirect_stdout(io.StringIO()):
        base.main("verify")
    paths = sorted(HERE.glob("*.py")) + [
        SOURCE,
        HERE / "PROTOCOL.md",
        ROOT / "tests/test_pcr02.py",
        base.LOCK,
        base.START,
        *[base.HERE / p / "report.json" for p in ("development", "validation")],
    ]
    return {str(p.relative_to(ROOT)): c3.sha(p.read_bytes()) for p in paths}


def labels(r, tracks):
    for op, frame in zip(r["operations"], tracks, strict=True):
        op["track"] = c3.sha(frame.tobytes())


def trial(args):
    seed, scene, record = args
    task = ContactTrial(seed, scene, record)
    r = task.play()
    r["checks"] = audit(r, task.pixels, task.tracks)
    evidence = {}
    if record:
        evidence[scene + ".npz"] = mo4.replay(task.w)
    if task.pixels is not None:
        stream = io.BytesIO()
        Image.fromarray(task.pixels).save(stream, format="PNG")
        r["image"] = f"gel-{seed}-{scene}.png"
        evidence[r["image"]] = stream.getvalue()
    labels(r, task.tracks)
    return r, task.tracks, evidence


def probe(args):
    seed, kind, fault = args
    cell = Cell(kind, perturb(seed, kind))
    tick = 0
    ops = []
    tracks = []
    for index, name in enumerate(SEQUENCE):
        frames = []
        for _ in cell.run(name, fault, frames):
            tick += 1
        ops.append(
            dict(
                index=index,
                t=tick - cell.last["steps"],
                station="fixture",
                vessel=kind,
                **cell.last,
            )
        )
        tracks.append(np.asarray(frames, dtype=np.float32))
        if cell.last["reason"] != "ok":
            break
    r = dict(
        seed=seed,
        kind=kind,
        fault=fault,
        params=cell.params,
        steps=tick,
        operations=ops,
    )
    r["checks"] = probe_checks(r, tracks)
    labels(r, tracks)
    return r, tracks, {}


def rows(path):
    with gzip.open(path / "trials.jsonl.gz") as f:
        return [json.loads(s) for s in f]


def matrix(phase, probe_start):
    ref = rows(base.HERE / phase)
    jobs = [
        (r["seed"], r["scene"], phase == "validation" and r["seed"] == ref[0]["seed"])
        for r in ref
    ]
    controls = [
        (probe_start + i, k, f)
        for i in range(1 if phase == "development" else 4)
        for k in SPEC["inserts"]
        for f in FAULTS
    ]
    return ref, jobs, controls


def results(records, ref, probes):
    pairs = [compare(r, v) for r, v in zip(records, ref, strict=True)]
    controls = [
        dict(
            seed=p["seed"],
            kind=p["kind"],
            fault=p["fault"],
            reason=p["operations"][-1]["reason"],
            steps=p["steps"],
            checks=" ".join(p["checks"]),
        )
        for p in probes
    ]
    closed = [p for p in pairs if p["v2"] == "closed"]
    metrics = {}
    for k in SPEC["inserts"]:
        ops = [
            o
            for r in records
            for o in r["operations"]
            if o["kind"] == k and o["reason"] == "ok"
        ]

        def bound(key, fn):
            return fn((o[key] for o in ops if o[key] is not None), default=None)

        metrics[k] = dict(
            successes=dict(Counter(o["op"] for o in ops)),
            min_grip_N=bound("min_grip", min),
            min_clearance_mm=bound("carry_z", min),
            max_free_xy_mm=bound("free_xy", max),
            max_tilt_deg=bound("peak_tilt", max),
            min_held_deg=bound("held_min", min),
            max_sealed_deg=bound("sealed_max", max),
            min_rim_N=bound("rim_min", min),
            max_tool_N=bound("peak_tool", max),
        )
    summary = dict(
        trials=len(records),
        closed=len(closed),
        held=len(records) - len(closed),
        failed=sum(bool(p["differences"] or p["checks"]) for p in pairs),
        v1_only_sealed=sum(bool(p["v1_only_sealed"]) for p in pairs),
        mean_completed_s={
            k: round(sum(p[k] for p in closed) / len(closed), 4)
            for k in ("v1_s", "v2_s", "delta_s", "contact_s")
        }
        if closed
        else None,
        operations=sum(len(r["operations"]) for r in records),
        reasons=dict(Counter(o["reason"] for r in records for o in r["operations"])),
        contacts=metrics,
        probes=len(probes),
        probe_reasons=dict(Counter(p["reason"] for p in controls)),
        probe_failed=sum(bool(p["checks"]) for p in controls),
    )
    return summary, {
        "comparison.csv": c3.csv_bytes(pairs),
        "probes.csv": c3.csv_bytes(controls),
    }


def evaluate(phase, probe_start, source, policy, replay=False):
    folder = HERE / phase
    ref, jobs, controls = matrix(phase, probe_start)
    files = {}

    def save(name, blob):
        files[name] = c3.artifact(folder / name, blob, replay)

    records = []
    probes = []
    raw = {}
    with ProcessPoolExecutor(max_workers=6) as pool:
        for run, inputs, group in ((trial, jobs, records), (probe, controls, probes)):
            for r, tracks, evidence in pool.map(run, inputs):
                for name, blob in evidence.items():
                    save(name, blob)
                for o, a in zip(r["operations"], tracks, strict=True):
                    raw.setdefault(o["track"], a)
                group.append(r)
                print(
                    r["seed"],
                    r.get("scene", r.get("kind")),
                    r.get("status", r.get("fault")),
                    r["checks"],
                    flush=True,
                )
    stream = io.BytesIO()
    np.savez_compressed(stream, **raw)
    save("contacts.npz", stream.getvalue())
    save(
        "trials.jsonl.gz",
        gzip.compress(b"".join(c3.wire(r) + b"\n" for r in records), mtime=0),
    )
    save("probes.json", c3.document(probes))
    summary, tables = results(records, ref, probes)
    for name, data in tables.items():
        save(name, data)
    report = dict(
        phase=phase,
        source=source,
        policy=policy,
        reference=c3.sha((base.HERE / phase / "report.json").read_bytes()),
        paired_seeds=sorted({r["seed"] for r in records}),
        probe_seed=probe_start,
        dt_s=DT,
        substeps=SUB,
        max_steps=mo4.BUDGET,
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mj.__version__,
        pillow=Image.__version__,
        files=dict(files),
        summary=summary,
    )
    save("report.json", c3.document(report))
    print(summary, flush=True)


def verify(phase, probe_start, policy):
    folder = HERE / phase
    report = c3.load(folder / "report.json")
    if (report["phase"], report["policy"], report["probe_seed"]) != (
        phase,
        policy,
        probe_start,
    ):
        raise ValueError("changed inputs")
    for name, digest in report["files"].items():
        if c3.sha((folder / name).read_bytes()) != digest:
            raise ValueError(name)
    ref, jobs, controls = matrix(phase, probe_start)
    records = rows(folder)
    probes = c3.load(folder / "probes.json")
    if [(r["seed"], r["scene"]) for r in records] != [task[:2] for task in jobs] or [
        (p["seed"], p["kind"], p["fault"]) for p in probes
    ] != controls:
        raise ValueError("matrix")
    with np.load(folder / "contacts.npz", allow_pickle=False) as archive:
        raw = dict(archive)
    if any(c3.sha(f.tobytes()) != k for k, f in raw.items()):
        raise ValueError("trajectory hash")
    for r in records + probes:
        tracks = [raw[o["track"]] for o in r["operations"]]
        if "fault" in r:
            checks = probe_checks(r, tracks)
        else:
            pixels = None
            if r.get("image"):
                with Image.open(folder / r["image"]) as image:
                    pixels = np.asarray(image)
            checks = audit(r, pixels, tracks)
        if checks != r["checks"]:
            raise ValueError(("audit", r["seed"], checks))
    summary, tables = results(records, ref, probes)
    for k, v in tables.items():
        c3.artifact(folder / k, v, True)
    if report["summary"] != summary:
        raise ValueError("summary")
    return report


def main(mode):
    files = sources()
    policy = c3.sha(c3.wire(files))

    def clean():
        if c3.git("status", "--porcelain", "--", str(HERE), *files):
            raise ValueError("commit study inputs first")
        return c3.git("rev-parse", "HEAD")

    if mode == "development" and not LOCK.exists():
        evaluate(mode, DEV, clean(), policy)
        return verify(mode, DEV, policy)
    dev = verify("development", DEV, policy)
    if mode == "freeze":
        if dev["summary"]["failed"] or dev["summary"]["probe_failed"]:
            raise ValueError("development failures")
        return c3.artifact(
            LOCK,
            c3.document(
                dict(source=clean(), files=files, policy=policy, development=dev)
            ),
            False,
        )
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
                    probe_seed=6200000000 + secrets.randbelow(100000000),
                    freeze=stamp,
                )
            ),
            False,
        )
    elif mode not in ("verify", "audit"):
        raise ValueError(mode)
    start = c3.load(START)
    if start["freeze"] != stamp:
        raise ValueError("lock")
    if mode == "audit":
        evaluate("development", DEV, dev["source"], policy, True)
    if mode != "verify":
        evaluate(
            "validation", start["probe_seed"], start["source"], policy, mode == "audit"
        )
    result = verify("validation", start["probe_seed"], policy)
    if result["source"] != start["source"]:
        raise ValueError("source")
    print(result["summary"])
    return result


if __name__ == "__main__":
    main(sys.argv[1])
