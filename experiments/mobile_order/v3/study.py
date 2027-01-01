"""MO3 preregistered development, freeze, public validation and exact replay."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import io
import platform
import secrets
import sqlite3
import sys
import mujoco
import numpy as np

from ...capabilities.v3 import run as c3
from ..v2 import study as mo2
from . import fleet, stock, volume

HERE = Path(__file__).resolve().parent
LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"
DEV = 79500


def sources():
    mo2.main("verify")
    paths = [
        *sorted(HERE.glob("*.py")),
        HERE / "PROTOCOL.md",
        c3.ROOT / "tests/test_fleet.py",
        mo2.LOCK,
        mo2.START,
        mo2.HERE / "validation/report.json",
        c3.ROOT / "experiments/device_handoff/v1/ports.py",
        c3.ROOT / "experiments/device_handoff/v1/instruments.py",
    ]
    return {str(p.relative_to(c3.ROOT)): c3.sha(p.read_bytes()) for p in paths}


def clean():
    if c3.git("status", "--porcelain", "--", str(HERE), *sources()):
        raise ValueError("commit inputs first")
    return c3.git("rev-parse", "HEAD")


def lines(rows):
    return volume.gzip_bytes(b"".join(c3.wire(r) + b"\n" for r in rows))


def travel(args):
    seed, scene, first = args
    return [
        fleet.run(seed, scene, parallel, seed == first) for parallel in (False, True)
    ]


def lane_report(pairs, save):
    rows = []
    for pair in pairs:
        first, second = pair
        if any(first[k] != second[k] for k in ("seed", "scene", "plans", "ready")):
            raise ValueError("unequal conditions")
        for r in pair:
            rows.append(
                {
                    k: v
                    for k, v in r.items()
                    if k
                    not in ("frames", "events", "contacts", "plans", "ready", "issues")
                }
                | {"issues": " ".join(r["issues"])}
            )
    save("fleet.xml", fleet.xml().encode())
    save("fleet.jsonl.gz", lines(r for pair in pairs for r in pair))
    save("lanes.csv", c3.csv_bytes(rows))
    regular = [r for r in rows if r["scene"] != "blocked"]

    def seconds(parallel):
        return round(sum(r["seconds"] for r in regular if r["parallel"] == parallel), 3)

    return dict(
        total=len(rows),
        failed=sum(bool(r["issues"]) for r in rows),
        serial_s=seconds(False),
        concurrent_s=seconds(True),
        min_mm=min(r["min_mm"] for r in rows),
        max_slip_mm=max(r["slip_mm"] for r in rows),
        holds=sum(r["stopped"] for r in rows),
        steps=sum(r["steps"] for r in rows),
    )


def orders(start, count, tuning, save):
    rows = []
    frames = {}
    with (
        TemporaryDirectory() as tmp,
        mo2.dispatch() as command,
        volume.feedback(tuning) as step,
    ):
        path = Path(tmp)
        challenges = stock.challenges(path / "challenges.sqlite")
        packs = stock.Magazine(path / "magazine.sqlite", 6 * count)
        expected = []
        for seed in range(start, start + count):
            for mode in mo2.MODES:
                # The two shortage fixtures intentionally use their original broken/partial stock.
                cabinet = None if mode in ("missing_tip", "full") else packs
                p = stock.Order(seed, mode, step, cabinet)
                try:
                    r = p.execute(command)
                    r["issues"] = mo2.assess(p, r)
                    r["order"] = p.order
                    r["package"] = p.package
                    rows.append(r)
                    if seed == start:
                        frames[mode] = np.array(p.images)
                    if p.package:
                        box, waste = p.package
                        expected.extend(
                            dict(job=p.order, box=box, bin=waste, action=act, hole=i)
                            for act, i in (
                                ("reserve", -1),
                                ("mount", 0),
                                ("eject", 0),
                                ("mount", 1),
                                ("eject", 1),
                                ("empty", -1),
                                ("waste", -1),
                            )
                        )
                    print(seed, mode, r["reason"], r["issues"], flush=True)
                finally:
                    p.close()
        ledger = packs.events()
        allocated = [r["package"] for r in rows if r["package"]]
        if (
            ledger != expected
            or len(allocated) != 6 * count
            or any(len(set(k)) != 6 * count for k in zip(*allocated))
        ):
            raise ValueError("inventory ledger")
    save("stock.csv", c3.csv_bytes(ledger))
    save(
        "orders.csv",
        c3.csv_bytes(
            dict(
                seed=r["seed"],
                mode=r["mode"],
                item=r["item"],
                holder=r["holder"],
                closed=r["closed"],
                stop=r["reason"],
                issues=" ".join(r["issues"]),
                seconds=r["seconds"],
                images=len(r["images"]),
                moves=len(r["moves"]),
                max_mm=max((e["mm"] for e in r["moves"]), default=None),
                tips=len(r["volumes"]),
                box=(r["package"] or [""])[0],
            )
            for r in rows
        ),
    )
    save("records.jsonl.gz", lines(rows))
    buf = io.BytesIO()
    np.savez_compressed(buf, **frames)
    save("wrist.npz", buf.getvalue())
    return dict(
        total=len(rows),
        failed=sum(bool(r["issues"]) for r in rows),
        closed=sum(r["closed"] for r in rows),
        tips=sum(len(r["volumes"]) for r in rows),
        moves=sum(len(r["moves"]) for r in rows),
        max_mm=max(e["mm"] for r in rows for e in r["moves"]),
        images=sum(len(r["images"]) for r in rows),
        packages=len(allocated),
        challenges=challenges,
    )


def run(phase, start, tuning, commit, audit=False):
    folder = HERE / phase
    dev = phase == "development"
    files = {}

    def save(name, data):
        files[name] = c3.artifact(folder / name, data, audit)

    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = list(
            (s, scene, start)
            for s in range(start, start + (2 if dev else 12))
            for scene in fleet.SCENES
        )
        scheduled = pool.map(travel, jobs)
        if dev:
            tuning, artifacts = volume.search()
            scores = {}
        else:
            scores, artifacts = volume.compare(tuning, start + 100)
        print("volume", tuning, scores.get("regressions"), flush=True)
        for k, v in artifacts.items():
            save(k, v)
        lanes = lane_report(list(scheduled), save)
    print(lanes, flush=True)
    motion = orders(start + 20, 1 if dev else 3, tuning, save)
    report = dict(
        phase=phase,
        source=commit,
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mujoco.__version__,
        sqlite=sqlite3.sqlite_version,
        start=start,
        tuning=tuning,
        lanes=lanes,
        motion=motion,
        volume=scores,
        files=dict(files),
    )
    save("report.json", c3.document(report))
    print(motion, flush=True)


def verify(phase):
    report = c3.load(HERE / phase / "report.json")
    for k, v in report["files"].items():
        if c3.sha((HERE / phase / k).read_bytes()) != v:
            raise ValueError(k)
    return report


def main(mode):
    src = sources()
    if mode == "development" and not LOCK.exists():
        return run(mode, DEV, None, clean())
    dev = verify("development")
    policy = c3.sha(c3.wire([src, dev["tuning"]]))
    if mode == "freeze":
        if dev["lanes"]["failed"] or dev["motion"]["failed"]:
            raise ValueError("development issues")
        return c3.artifact(
            LOCK,
            c3.document(
                dict(source=clean(), files=src, development=dev, policy=policy)
            ),
            False,
        )
    lock = c3.load(LOCK)
    if lock["files"] != src or lock["development"] != dev or lock["policy"] != policy:
        raise ValueError("MO3 changed")
    stamp = c3.sha(LOCK.read_bytes())
    if mode == "validate":
        c3.artifact(
            START,
            c3.document(
                dict(
                    source=clean(),
                    start=4900000000 + secrets.randbelow(100000000),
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
        run("development", DEV, None, dev["source"], True)
    if mode != "verify":
        run("validation", d["start"], dev["tuning"], d["source"], mode == "audit")
    v = verify("validation")
    if (v["source"], v["start"], v["tuning"]) != (
        d["source"],
        d["start"],
        dev["tuning"],
    ):
        raise ValueError("validation origin")
    print(v["lanes"], v["motion"])


if __name__ == "__main__":
    main(sys.argv[1])
