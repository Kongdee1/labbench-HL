"""Write-once archive. 'resume' can only fill missing shards for an already drawn seed."""

import argparse
import gzip
import io
import json
import platform
import secrets
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from itertools import groupby
from datetime import datetime, timezone
import numpy as np
import mujoco as mj
from PIL import Image
from ..v5 import study as s
from .model import HERE, SOURCE, DRIVE
from .matrix import matrix, DEV, ORIGINAL
from .run import solve
from .audit import check

c3 = s.c3
LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"
PHASES = ("public", "independent")
DEVFILE = HERE / "development/start.json"


def sources():
    with redirect_stdout(io.StringIO()):
        s.main("verify")
    paths = sorted(HERE.glob("*.py")) + [
        SOURCE,
        HERE / "PROTOCOL.md",
        s.LOCK,
        s.START,
        s.HERE / "validation/report.json",
        s.HERE / "assembly-corners.csv",
        s.ROOT / "scripts/pcr05_review.py",
        s.ROOT / "library/parts/pcr-v6.csv",
        s.ROOT / "tests/test_pcr06.py",
    ]
    return {str(p.relative_to(s.ROOT)): c3.sha(p.read_bytes()) for p in paths}


def build_stamp(files):
    if c3.git("status", "--porcelain", "--", *files, str(LOCK)):
        raise ValueError("commit frozen sources first")
    return dict(
        source=c3.git("rev-parse", "HEAD"),
        policy=c3.sha(c3.wire(files)),
        timestamp=datetime.now(timezone.utc).isoformat(),
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mj.__version__,
        pillow=Image.__version__,
        dt=s.DT,
        substeps=s.SUB,
        near_detent_step=s.STEP / 4,
        budget=s.mo4.BUDGET,
    )


def pack(data):
    return gzip.compress(b"".join(c3.wire(r) + b"\n" for r in data), mtime=0)


def unpack(path):
    with gzip.open(path) as f:
        return [json.loads(x) for x in f]


def root(phase, v):
    return (
        HERE / "development" if phase == "development" else START.parent / phase
    ) / v


def batches(phase, v, stamp):
    seed = ORIGINAL if phase == "public" else stamp["seed"]
    spec, tools, origin = matrix(phase, v, seed)
    for label in (
        "trials",
        "repeat",
        "aging",
        "probes",
        "corners",
        "shift",
        "drive",
        "wear",
    ):
        inputs = spec[label]
        if label == "trials":
            inputs = [list(g) for _, g in groupby(inputs, key=lambda x: x["seed"])]
        if inputs:
            yield label, [(label, v, p) for p in inputs]
    poles = DRIVE["sweep_hz"] if phase == "independent" else [DRIVE["pole_hz"]]
    yield "witness", [("witness", v, tools, origin, poles)]


def archive(folder, results, audit):
    files = {}

    def save(path, data):
        files[path] = c3.artifact(folder / path, data, audit)

    folder.mkdir(parents=True, exist_ok=True)
    bank = {}
    rows = []
    for result in results:
        if folder.name == "witness":
            w, bank = result
            save("results.json", c3.document(w))
            for name, data in w.items():
                save(name + ".csv", c3.csv_bytes(data))
            break
        for r, tracks, proof in result:
            for k, raw in proof.items():
                save(k, raw)
            for o, f in zip(r["operations"], tracks, strict=True):
                key = o["track"] = c3.sha(f.tobytes())
                bank.setdefault(key, f)
            rows.append(r)
    if rows:
        save("records.jsonl.gz", pack(rows))
    buf = {}
    size = n = 0

    def flush():
        storage = io.BytesIO()
        np.savez_compressed(storage, **buf)
        save(f"tracks-{n:02}.npz", storage.getvalue())

    for key, f in bank.items():
        buf[key] = f
        size += f.nbytes
        if size >= 64000000:
            flush()
            n += 1
            buf = {}
            size = 0
    if buf:
        flush()
    save("manifest.json", c3.document(files))


def read(folder):
    files = c3.load(folder / "manifest.json")
    bank = {}
    for key, digest in files.items():
        path = folder / key
        if c3.sha(path.read_bytes()) != digest:
            raise ValueError(path)
        if key.startswith("tracks-"):
            with np.load(path, allow_pickle=False) as raw:
                bank.update(raw)
    if any(
        c3.sha(f.tobytes()) != k or not np.isfinite(f).all() for k, f in bank.items()
    ):
        raise ValueError("bad track")
    data = (
        c3.load(folder / "results.json")
        if folder.name == "witness"
        else unpack(folder / "records.jsonl.gz")
    )
    return data, bank


def joint(r):
    return bool(
        r["operations"]
        and not r["checks"]
        and not r.get("stop")
        and r["operations"][-1]["reason"] == "ok"
        and r["operations"][-1]["op"] == "return"
        and all(o["strength_ok"] and o["fatigue_ok"] for o in r["operations"])
    )


def assess(folder, v, inputs):
    rows, bank = read(folder)
    label = folder.name
    if label == "witness":
        _, _, tools, _, poles = inputs[0]
        if (
            [(x["task"], x["shift_mm"]) for x in rows["utility"]] != tools
            or len(rows["pull"]) != 4
            or len(rows["static"]) != 8
        ):
            raise ValueError("witnesses")
        for x in rows["utility"]:
            if x["variant"] != v or len(bank[x["track"]]) != x["steps"] + 1:
                raise ValueError("utility")
        for x in rows["pull"]:
            f = bank[x["track"]]
            if x["keeper_N"] != f[:, 3:5].max() or x["travel_mm"] != f[:, 2].max():
                raise ValueError("pull")
        if len(rows["frequency"]) != len(poles) * len(DRIVE["sine_hz"]) * 5:
            raise ValueError("response")
        return dict(
            utility=dict(Counter(r["reason"] for r in rows["utility"])),
            pull=sum(x["ok"] for x in rows["pull"]),
            static=sum(x["ok"] for x in rows["static"]),
            frequency=len(rows["frequency"]),
        )
    orders = label == "trials"
    cases = [x for _, _, ps in inputs for x in (ps if orders else [ps])]
    for r, p in zip(rows, cases, strict=True):
        if r["variant"] != v or any(
            r[k] != val for k, val in p.items() if k != "record"
        ):
            raise ValueError("input drift")
        pix = None
        if r.get("image"):
            with Image.open(folder / r["image"]) as im:
                pix = np.asarray(im)
        tracks = [bank[o["track"]] for o in r["operations"]]
        if check(r, tracks, pix) != r["checks"]:
            raise ValueError("check drift")
    stats = dict(
        n=len(rows),
        errors=sum(bool(r["checks"]) for r in rows),
        actions=sum(len(r["operations"]) for r in rows),
        max_MPa=max(s.peak(r, "stress_MPa") for r in rows),
    )
    if orders:
        good = [x["seconds"] for x in rows if x["status"] == "closed"]
        stats.update(
            closed=len(good),
            held=len(rows) - len(good),
            mean_s=round(sum(good) / len(good), 6) if good else None,
        )
        if folder.parents[1].name == "public":
            old = s.rows(s.HERE / "validation" / v)
            stats["changed"] = sum(
                bool(s.old.compare(r, b)["differences"])
                for r, b in zip(rows, old, strict=True)
            )
    else:
        stats.update(
            joint=sum(map(joint, rows)),
            outcomes=dict(
                Counter(
                    r["stop"]["reason"]
                    if r.get("stop")
                    else r["operations"][-1]["reason"]
                    for r in rows
                )
            ),
        )
        if label == "probes":
            design = [
                r
                for r in rows
                if r["group"] == "paired"
                and r["fault"] in ("normal", "load")
                and r["zone"] == "middle"
            ]
            stats["design"] = dict(
                n=len(design),
                joint=sum(map(joint, design)),
                peak=max(s.peak(r, "stress_MPa") for r in design),
            )
        if label in ("repeat", "aging"):
            stats["cycles"] = {
                r["kind"]: sum(
                    o["op"] == "close" and o["reason"] == "ok" for o in r["operations"]
                )
                for r in rows
            }
    return stats


def evaluate(stamp, phases, mode, workers):
    # Schedule expensive orders and endurance early. Keep writes in fixed, reproducible order.
    specs = [
        (phase, v, dict(batches(phase, v, stamp)))
        for phase in phases
        for v in s.VARIANTS
    ]
    groups = [
        (phase, v, label, spec[label])
        for label in (
            "trials",
            "aging",
            "repeat",
            "probes",
            "shift",
            "drive",
            "wear",
            "corners",
            "witness",
        )
        for phase, v, spec in specs
        if label in spec
    ]
    summary = {}
    files = {}
    with ProcessPoolExecutor(workers) as pool:
        queue = []
        for phase, v, label, inputs in groups:
            folder = root(phase, v) / label
            cached = (folder / "manifest.json").is_file()
            if mode == "verify" or (mode == "resume" and cached):
                queue.append(None)
            else:
                queue.append(pool.map(solve, inputs))
        for (phase, v, label, inputs), futures in zip(groups, queue, strict=True):
            folder = root(phase, v) / label
            name = f"{phase}/{v}/{label}"
            if futures is not None:

                def progress():
                    for i, item in enumerate(futures, 1):
                        if i % 25 == 0:
                            print(name, i, len(inputs), flush=True)
                        yield item

                archive(folder, progress(), mode == "audit")
            stats = assess(folder, v, inputs)
            files[name] = c3.sha((folder / "manifest.json").read_bytes())
            summary.setdefault(phase, {}).setdefault(v, {})[label] = stats
            print(name, stats, flush=True)
    report = dict(start=stamp, manifests=files, summary=summary)
    path = (DEVFILE if phases == ("development",) else START).parent / "report.json"
    c3.artifact(path, c3.document(report), mode in ("verify", "audit") or path.exists())
    return report


def main(mode, workers=10):
    files = sources()
    policy = c3.sha(c3.wire(files))
    if mode == "development" and not LOCK.exists():
        stamp = dict(build_stamp(files), seed=DEV)
        c3.artifact(DEVFILE, c3.document(stamp), False)
        return evaluate(stamp, ("development",), mode, workers)
    dev = c3.load(DEVFILE)
    if dev["policy"] != policy or dev["seed"] != DEV:
        raise ValueError("development mismatch")
    report = evaluate(
        dev, ("development",), "audit" if mode == "audit" else "verify", workers
    )
    if mode == "freeze":
        for variant, r in report["summary"]["development"].items():
            if (
                r["trials"]["errors"]
                or r["trials"]["closed"] != 1
                or r["probes"]["errors"]
                or r["shift"]["errors"]
                or r["witness"]["utility"] != {"ok": 8}
                or r["witness"]["pull"] != 4
                or r["witness"]["static"] != 8
                or variant == "back"
                and (r["probes"]["design"]["joint"] != 10 or r["repeat"]["errors"])
            ):
                raise ValueError("inspect development")
        if c3.git("status", "--porcelain", "--", str(DEVFILE.parent)):
            raise ValueError("commit development")
        return c3.artifact(
            LOCK,
            c3.document(dict(build_stamp(files), files=files, development=report)),
            False,
        )
    lock = c3.load(LOCK)
    if (
        lock["files"] != files
        or lock["development"] != report
        or policy != lock["policy"]
    ):
        raise ValueError("inputs changed")
    digest = c3.sha(LOCK.read_bytes())
    if mode == "validate":
        stamp = dict(
            build_stamp(files),
            freeze=digest,
            seed=9700000000 + secrets.randbelow(100000000),
        )
        c3.artifact(START, c3.document(stamp), False)
    stamp = c3.load(START)
    if stamp["freeze"] != digest or stamp["policy"] != policy:
        raise ValueError("draw mismatch")
    return evaluate(stamp, PHASES, mode, workers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "mode",
        choices=("development", "freeze", "validate", "resume", "verify", "audit"),
    )
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    main(args.mode, args.workers)
