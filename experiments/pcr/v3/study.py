"""Write-once development, paired public regression and fresh dry mechanical tests."""

import gzip
import io
import json
import platform
import secrets
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from collections import Counter
import numpy as np
import mujoco as mj
from PIL import Image

from ..v2 import study as before
from ..v2.study import c3, mo4, DEV, rows
from .trial import RackTrial
from .model import HERE, ROOT, SOURCE, SPEC, SUB, DT, STEP
from .cell import Cell, fixture
from .audit import ORDER, FAULTS, audit, series, compare, survey
from . import utility

LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"


def sources():
    with redirect_stdout(io.StringIO()):
        before.main("verify")
    inputs = sorted(HERE.glob("*.py")) + [
        SOURCE,
        HERE / "PROTOCOL.md",
        ROOT / "tests/test_pcr03.py",
        before.LOCK,
        before.START,
        ROOT / "experiments/contact/v6/parameters.json",
        *(before.HERE / p / "report.json" for p in ("development", "validation")),
    ]
    return {str(p.relative_to(ROOT)): c3.sha(p.read_bytes()) for p in inputs}


def matrix(phase, seed):
    original = rows(before.HERE / phase)
    tasks = [
        (
            r["seed"],
            r["scene"],
            phase == "validation" and r["seed"] == original[0]["seed"],
        )
        for r in original
    ]
    tests = []
    for i in range(1 if phase == "development" else 3):
        for k in SPEC["rack"]:
            for z in ("middle", "edge", "corner"):
                tests.append((seed + i, k, z, "normal", SPEC["loads"]["nominal"]))
            for fault in FAULTS:
                tests.append((seed + i, k, "middle", fault, SPEC["loads"]["nominal"]))
            for pair in SPEC["loads"]["pairs"]:
                if pair != SPEC["loads"]["nominal"]:
                    tests.append((seed + i, k, "middle", "load", pair))
    return original, tasks, tests


def trial(args):
    seed, scene, record = args
    job = RackTrial(seed, scene, record)
    r = job.play()
    r["checks"] = audit(r, job.pixels, job.tracks)
    before.labels(r, job.tracks)
    proof = {}
    if record:
        proof[scene + ".npz"] = mo4.replay(job.w)
    if job.pixels is not None:
        f = io.BytesIO()
        Image.fromarray(job.pixels).save(f, format="PNG")
        r["image"] = f"image-{seed}-{scene}.png"
        proof[r["image"]] = f.getvalue()
    return r, job.tracks, proof


def check_probe(r, tracks):
    checks = series(r, tracks)
    fault = r["fault"]
    last = r["operations"][-1]
    if fault in FAULTS:
        if last["reason"] != FAULTS[fault]:
            checks.append("diagnosis")
        if fault in ("tight", "narrow") and "neighbor_" not in (
            last["unexpected"] or ""
        ):
            checks.append("neighbor")
        if fault == "jam" and "railStop" not in (last["unexpected"] or ""):
            checks.append("rail")
        if fault == "offset" and "socket" not in (last["unexpected"] or ""):
            checks.append("socket")
    elif fault == "normal" and (last["op"] != "return" or last["reason"] != "ok"):
        checks.append("nominal")
    return checks


def probe(args):
    seed, kind, zone, fault, loads = args
    cell = Cell(kind, fixture(seed, kind, zone), loads, fault)
    ops = []
    tracks = []
    t = 0
    for i, name in enumerate(ORDER):
        f = []
        for _ in cell.run(name, frames=f):
            pass
        tracks.append(np.asarray(f, dtype=np.float32))
        ops.append(dict(index=i, t=t, vessel=kind, station="fixture", **cell.last))
        t += cell.last["steps"]
        if cell.last["reason"] != "ok":
            break
    r = dict(
        seed=seed,
        kind=kind,
        params=cell.params,
        fault=fault,
        loads=loads,
        zone=zone,
        steps=t,
        operations=ops,
    )
    r["checks"] = check_probe(r, tracks)
    before.labels(r, tracks)
    return r, tracks, {}


def totals(records, ref, probes, tools):
    paired = [compare(r, v) for r, v in zip(records, ref, strict=True)]
    closed = [p for p in paired if p["v3"] == p["v2"] == "closed"]
    controls = []
    for r in probes:
        o = r["operations"][-1]

        def peak(name, field):
            return max(
                (
                    a[field]
                    for a in r["operations"]
                    if a["op"] == name and a[field] is not None
                ),
                default=None,
            )

        controls.append(
            dict(
                seed=r["seed"],
                kind=r["kind"],
                zone=r["zone"],
                fault=r["fault"],
                open_N=r["loads"][0],
                close_N=r["loads"][1],
                op=o["op"],
                reason=o["reason"],
                pair=o["unexpected"],
                open_snap_N=peak("open", "snap_N"),
                close_snap_N=peak("close", "snap_N"),
                max_press_N=peak("close", "tool_N"),
                max_reaction_N=max(v["reaction_N"] for v in r["operations"]),
                seconds=round(r["steps"] * DT, 3),
                checks=" ".join(r["checks"]),
            )
        )
    actions = [
        dict(
            seed=r["seed"],
            scene=r["scene"],
            **{k: v for k, v in o.items() if k != "phases"},
        )
        for r in records
        for o in r["operations"]
    ]
    gaps = list(survey())
    summary = dict(
        jobs=len(paired),
        paired_closed=len(closed),
        held=sum(p["v3"] != "closed" for p in paired),
        failed=sum(bool(r["checks"] or r["differences"]) for r in paired),
        mean_seconds={
            k: round(sum(r[k] for r in closed) / len(closed), 6) if closed else None
            for k in ("v2_s", "v3_s", "delta_s")
        },
        reasons=dict(Counter(r["reason"] for r in actions)),
        operations=len(actions),
        normal_probes=sum(p["fault"] == "normal" for p in controls),
        fault_probes=sum(p["fault"] in FAULTS for p in controls),
        load_sweep=dict(
            Counter(
                p["reason"]
                for p in controls
                if p["fault"] == "load"
                or (p["fault"] == "normal" and p["zone"] == "middle")
            )
        ),
        control_errors=sum(bool(p["checks"]) for p in controls),
        utility=dict(Counter(r["reason"] for r in tools)),
        clear_slots={
            k: sum(r["clear"] for r in gaps if r["layout"] == k)
            for k in ("pitch", "tight", "narrow")
        },
    )
    tables = {
        name + ".csv": c3.csv_bytes(group)
        for name, group in (
            ("comparison", paired),
            ("actions", actions),
            ("probes", controls),
            ("slots", gaps),
            ("utility", [{k: v for k, v in r.items() if k != "phases"} for r in tools]),
        )
    }
    return summary, tables


def evaluate(phase, seed, source, policy, replay=False):
    origin, jobs, controls = matrix(phase, seed)
    folder = HERE / phase
    files = {}
    tracks = {}

    def save(name, data):
        files[name] = c3.artifact(folder / name, data, replay)

    records = []
    probes = []
    tools = []
    with ProcessPoolExecutor(max_workers=7) as pool:
        for fn, batch, group in ((trial, jobs, records), (probe, controls, probes)):
            for r, frames, proof in pool.map(fn, batch):
                for key, blob in proof.items():
                    save(key, blob)
                for o, f in zip(r["operations"], frames, strict=True):
                    tracks.setdefault(o["track"], f)
                group.append(r)
                print(
                    r["seed"],
                    r.get("scene", r.get("kind")),
                    r.get("status", r.get("fault")),
                    r["checks"],
                    flush=True,
                )
    for task in utility.TASKS:
        for shift in [0] if phase == "development" else [0, -0.25, 0.25]:
            note, f = utility.run(task, shift)
            note["track"] = c3.sha(f.tobytes())
            tracks[note["track"]] = f
            tools.append(note)
    buf = io.BytesIO()
    np.savez_compressed(buf, **tracks)
    save("tracks.npz", buf.getvalue())
    for name, group in (("trials", records), ("probes", probes)):
        save(
            name + ".jsonl.gz",
            gzip.compress(b"".join(c3.wire(v) + b"\n" for v in group), mtime=0),
        )
    save("utility.json", c3.document(tools))
    summary, tables = totals(records, origin, probes, tools)
    for k, v in tables.items():
        save(k, v)
    report = dict(
        phase=phase,
        source=source,
        policy=policy,
        paired_seeds=sorted({r["seed"] for r in records}),
        probe_seed=seed,
        python=platform.python_version(),
        mujoco=mj.__version__,
        numpy=np.__version__,
        pillow=Image.__version__,
        dt=DT,
        substeps=SUB,
        step=STEP,
        budget=mo4.BUDGET,
        files=dict(files),
        summary=summary,
    )
    save("report.json", c3.document(report))
    print(summary)


def read_probes(folder):
    with gzip.open(folder / "probes.jsonl.gz") as f:
        return [json.loads(s) for s in f]


def verify(phase, seed, policy):
    folder = HERE / phase
    meta = c3.load(folder / "report.json")
    if (meta["phase"], meta["probe_seed"], meta["policy"]) != (phase, seed, policy):
        raise ValueError("config")
    for file, digest in meta["files"].items():
        if c3.sha((folder / file).read_bytes()) != digest:
            raise ValueError(file)
    ref, jobs, controls = matrix(phase, seed)
    records = rows(folder)
    probes = read_probes(folder)
    tools = c3.load(folder / "utility.json")
    if [(r["seed"], r["scene"]) for r in records] != [j[:2] for j in jobs]:
        raise ValueError("jobs")
    if [
        (r["seed"], r["kind"], r["zone"], r["fault"], r["loads"]) for r in probes
    ] != controls:
        raise ValueError("tests")
    with np.load(folder / "tracks.npz", allow_pickle=False) as f:
        bank = dict(f)
    if any(c3.sha(a.tobytes()) != k for k, a in bank.items()):
        raise ValueError("trajectories")
    for r in records + probes:
        arrays = [bank[o["track"]] for o in r["operations"]]
        if "scene" in r:
            pixels = None
            if r.get("image"):
                with Image.open(folder / r["image"]) as im:
                    pixels = np.asarray(im)
            errors = audit(r, pixels, arrays)
        else:
            errors = check_probe(r, arrays)
        if errors != r["checks"]:
            raise ValueError((r["seed"], errors))
    for tool in tools:
        f = bank[tool["track"]]
        if len(f) != tool["steps"] + 1 or not np.isfinite(f).all():
            raise ValueError("utility")
    summary, tables = totals(records, ref, probes, tools)
    for k, v in tables.items():
        c3.artifact(folder / k, v, True)
    if meta["summary"] != summary:
        raise ValueError("totals")
    return meta


def main(mode):
    files = sources()
    policy = c3.sha(c3.wire(files))

    def clean():
        if c3.git("status", "--porcelain", "--", str(HERE), *files):
            raise ValueError("commit first")
        return c3.git("rev-parse", "HEAD")

    if mode == "development" and not LOCK.exists():
        evaluate(mode, DEV, clean(), policy)
        return verify(mode, DEV, policy)
    dev = verify("development", DEV, policy)
    if mode == "freeze":
        if dev["summary"]["failed"] or dev["summary"]["control_errors"]:
            raise ValueError("inspect failures")
        return c3.artifact(
            LOCK,
            c3.document(
                dict(source=clean(), files=files, policy=policy, development=dev)
            ),
            False,
        )
    lock = c3.load(LOCK)
    if (lock["policy"], lock["development"], lock["files"]) != (policy, dev, files):
        raise ValueError("frozen inputs")
    stamp = c3.sha(LOCK.read_bytes())
    if mode == "validate":
        c3.artifact(
            START,
            c3.document(
                dict(
                    freeze=stamp,
                    source=clean(),
                    seed=7000000000 + secrets.randbelow(100000000),
                )
            ),
            False,
        )
    elif mode not in ("verify", "audit"):
        raise ValueError(mode)
    start = c3.load(START)
    if start["freeze"] != stamp:
        raise ValueError("stamp")
    if mode == "audit":
        evaluate("development", DEV, dev["source"], policy, True)
    if mode != "verify":
        evaluate("validation", start["seed"], start["source"], policy, mode == "audit")
    report = verify("validation", start["seed"], policy)
    if report["source"] != start["source"]:
        raise ValueError("source")
    print(report["summary"])
    return report


if __name__ == "__main__":
    main(sys.argv[1])
