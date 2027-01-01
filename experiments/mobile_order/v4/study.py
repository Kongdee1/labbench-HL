"""Write-once public MO4 study. Workers receive inputs only. The parent owns the comparisons."""

from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import redirect_stdout
import gzip
import io
import json
import platform
import secrets
import sqlite3
import sys
import mujoco
import numpy as np
from ...capabilities.v3 import run as c3
from ...capabilities.v3.channel import channel
from ...device_handoff.v3 import study as h3
from ..v3 import study as mo3
from .clearance import survey
from .judge import compare
from .model import HERE, DT, PARTS, INSTRUMENTS, ASSEMBLY
from .room import CASES, simulate, traffic
from .world import BUDGET

LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"
DEV = 81700
PHASES = ("development", "validation")


def sources():
    with redirect_stdout(io.StringIO()):
        mo3.main("verify")
        h3.main("verify")
    paths = [
        *sorted(HERE.glob("*.py")),
        HERE / "PROTOCOL.md",
        PARTS,
        INSTRUMENTS,
        ASSEMBLY,
        c3.ROOT / "tests/test_mo4.py",
    ]
    for baseline in (mo3, h3):
        paths.extend(
            (
                baseline.LOCK,
                baseline.START,
                *(baseline.HERE / p / "report.json" for p in PHASES),
            )
        )
    return {str(p.relative_to(c3.ROOT)): c3.sha(p.read_bytes()) for p in paths}


def baseline(phase):
    with gzip.open(mo3.HERE / phase / "fleet.jsonl.gz") as rows:
        lanes = [r for line in rows if (r := json.loads(line))["parallel"]]
    with gzip.open(h3.HERE / phase / "batches.jsonl.gz") as rows:
        orders = [b for line in rows if (b := json.loads(line))["spares"] == 1]
    if (len(lanes), len(orders)) != ((10, 80) if phase == "development" else (60, 544)):
        raise ValueError("pair count")
    return lanes, orders


def inputs(b):
    return [
        {k: r[k] for k in ("seed", "target", "multiplier", "fault")} for r in b["rows"]
    ]


def suite(phase, start):
    lanes, orders = baseline(phase)
    doubles = [
        b
        for b in orders
        if b["group"] == "regular" and b["width"] == 2 and b["scene"] == "clean"
    ]
    for j, b in enumerate(doubles[: 1 if phase == "development" else 3]):
        for scene in CASES:
            yield (
                "room",
                b,
                (inputs(b), scene, start + j),
                ("room-" + scene if not j else ""),
            )
    for r in lanes:
        yield (
            "fleet",
            r,
            (r["seed"], r["scene"]),
            ("fleet-" + r["scene"] if r["seed"] == lanes[0]["seed"] else ""),
        )
    selected = set()
    for b in orders:
        key = b["scene"]
        sample = (
            key in ("clean", "restart_b", "blackout_b", "wrong_ack")
            and key not in selected
            and b["width"] == 4
        )
        if sample:
            selected.add(key)
        yield "orders", b, (inputs(b), key, None), ("orders-" + key if sample else "")


def replay(world):
    f = io.BytesIO()
    photos = getattr(world, "photos", [])
    np.savez_compressed(
        f,
        t=np.array([t for t, _ in world.frames], dtype=np.int32),
        q=np.array([q for _, q in world.frames], dtype=np.float32),
        stamps=np.array([t for t, _ in photos], dtype=np.int32),
        rgb=np.asarray([p for _, p in photos], dtype=np.uint8),
    )
    return f.getvalue()


def trial(kind, args, record):
    if kind == "fleet":
        w, r = traffic(*args, record)
    else:
        with channel(c3.frozen()) as step:
            w, r = simulate(step, *args, record)
    return r, replay(w) if record else None


def totals(data):
    lanes = [r for r in data if r["kind"] == "fleet" and not r["stopped"]]
    batches = [r for r in data if r["kind"] == "orders"]
    rows = [row for r in batches for row in r["rows"]]
    coupled = [r for r in data if r["kind"] == "room"]
    return dict(
        runs=len(data),
        failed=sum(bool(r["issues"]) for r in data),
        steps=sum(r["steps"] for r in data),
        transfers=sum(len(r["moves"]) for r in data),
        min_mm=min(r["min_mm"] for r in data),
        max_mm=max(r["max_mm"] for r in data),
        offset_mm=max(r["offset_mm"] for r in data),
        grip_N=round(min(r["grip_N"] for r in data if r["grip_N"] is not None), 4),
        fleet=dict(
            matched=len(lanes),
            held=sum(bool(r.get("stopped")) for r in data),
            mo3_s=round(sum(r["prior_seconds"] for r in lanes), 3),
            mo4_s=round(sum(r["seconds"] for r in lanes), 3),
            min_mm=min(r["min_mm"] for r in lanes),
            prior_mm=min(r["prior_mm"] for r in lanes),
            parallel=sum(r["peak"] >= 2 for r in lanes),
            triple=sum(r["peak"] == 3 for r in lanes),
        ),
        orders=dict(
            batches=len(batches),
            orders=len(rows),
            h3_ticks=sum(r["prior_ticks"] for r in batches),
            paired=sum(not r["issues"] for r in batches),
            h3_closed=sum(r["prior_closed"] for r in rows),
            closed=sum(r["closed"] for r in rows),
            stopped=sum(r["stop"] not in ("", "blocked") for r in rows),
            blocked=sum(r["stop"] == "blocked" for r in rows),
            at_b=sum(r["slot"] == "B" for r in rows),
            starts=sum(r["starts"] for r in rows),
            returned=sum(bool(r["returned"]) for r in rows),
            seconds=round(sum(r["seconds"] for r in batches), 3),
        ),
        room=dict(
            cases=len(coupled),
            triple=sum(r["peak"] == 3 for r in coupled),
            scans=sum(e["event"] == "scan" for r in coupled for e in r["events"]),
            triple_s=round(sum(r["triple_s"] for r in coupled), 3),
            delivered=sum(r["seats"][0] == "nest1" for r in coupled),
            closed=sum(r["closed"] for r in coupled),
            held=sum(row["stop"] == "blocked" for r in coupled for row in r["rows"]),
            recovered=sum(r["resume_s"] is not None for r in coupled),
            max_service_mm_s=max(r["service_mm_s"] for r in coupled),
        ),
    )


def run(phase, start, commit, src, audit=False):
    tasks = list(suite(phase, start))
    folder = HERE / phase
    files = {}

    def save(name, blob):
        files[name] = c3.artifact(folder / name, blob, audit)

    data = [None] * len(tasks)
    recordings = {}
    with ProcessPoolExecutor(max_workers=10) as pool:
        futures = {
            pool.submit(trial, kind, args, bool(name)): n
            for n, (kind, _, args, name) in enumerate(tasks)
        }
        for count, f in enumerate(as_completed(futures), 1):
            n = futures[f]
            kind, ref, args, name = tasks[n]
            r, frames = f.result()
            data[n] = r
            r.update(kind=kind, replay=name)
            compare(r, ref)
            if frames:
                recordings[name] = frames
            if r["issues"]:
                print(n, kind, r["scene"], r["issues"], flush=True)
            if count % 20 == 0:
                print(count, len(data), flush=True)
    for name in sorted(recordings):
        save(name + ".npz", recordings[name])
    save("clearance.json", c3.document(survey()))
    save("runs.jsonl.gz", mo3.lines(data))
    save(
        "comparisons.csv",
        c3.csv_bytes(
            dict(
                trial=i,
                **{
                    k: r.get(k)
                    for k in "kind scene group batch seed seconds prior_seconds prior_ticks closed evac_s resume_s finish_s service_mm_s peak triple_s overlap_s min_mm max_mm offset_mm replay".split()
                },
                transfers=len(r["moves"]),
                issues=" ".join(r["issues"]),
            )
            for i, r in enumerate(data)
        ),
    )
    save(
        "orders.csv",
        c3.csv_bytes(
            dict(
                trial=i,
                kind=r["kind"],
                scene=r["scene"],
                group=r["group"],
                batch=r["batch"],
                **row,
            )
            for i, r in enumerate(data)
            for row in r.get("rows", [])
        ),
    )
    report = dict(
        phase=phase,
        source=commit,
        policy=c3.sha(c3.wire(src)),
        start=start,
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mujoco.__version__,
        sqlite=sqlite3.sqlite_version,
        dt_s=DT,
        max_steps=BUDGET,
        overall=totals(data),
        files=dict(files),
    )
    save("report.json", c3.document(report))
    print(report["overall"], flush=True)


def verify(phase):
    report = c3.load(HERE / phase / "report.json")
    for k, v in report["files"].items():
        if c3.sha((HERE / phase / k).read_bytes()) != v:
            raise ValueError(k)
    with gzip.open(HERE / phase / "runs.jsonl.gz") as rows:
        observed = totals([json.loads(line) for line in rows])
    if observed != report["overall"]:
        raise ValueError("totals")
    return report


def main(mode):
    src = sources()

    def clean():
        if c3.git("status", "--porcelain", "--", str(HERE), *src):
            raise ValueError("commit inputs first")
        return c3.git("rev-parse", "HEAD")

    if mode == "development" and not LOCK.exists():
        return run(mode, DEV, clean(), src)
    dev = verify("development")
    policy = c3.sha(c3.wire(src))
    if dev["policy"] != policy:
        raise ValueError("changed since development")
    if mode == "freeze":
        if dev["overall"]["failed"]:
            raise ValueError("development issues")
        return c3.artifact(
            LOCK,
            c3.document(
                dict(source=clean(), policy=policy, files=src, development=dev)
            ),
            False,
        )
    lock = c3.load(LOCK)
    if lock["policy"] != policy or lock["files"] != src or lock["development"] != dev:
        raise ValueError("MO4 changed")
    stamp = c3.sha(LOCK.read_bytes())
    if mode == "validate":
        c3.artifact(
            START,
            c3.document(
                dict(
                    source=clean(),
                    start=5100000000 + secrets.randbelow(100000000),
                    freeze=stamp,
                )
            ),
            False,
        )
    elif mode not in ("verify", "audit"):
        raise ValueError(mode)
    d = c3.load(START)
    if d["freeze"] != stamp:
        raise ValueError("freeze")
    if mode == "audit":
        run("development", DEV, dev["source"], src, True)
    if mode != "verify":
        run("validation", d["start"], d["source"], src, mode == "audit")
    v = verify("validation")
    if (v["source"], v["start"], v["policy"]) != (d["source"], d["start"], policy):
        raise ValueError("validation origin")
    print(v["overall"])


if __name__ == "__main__":
    main(sys.argv[1])
