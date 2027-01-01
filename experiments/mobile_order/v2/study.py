"""Write-once trials and byte-for-byte replay, separate from H1 and H2."""

import gzip
import io
import platform
import secrets
import sys
import numpy as np
import mujoco
from ...capabilities.v3 import run as c3
from ...capabilities.v3.channel import channel
from .mission import ROOT, HERE, OLD, POLICY, MODES, Mission, dispatch
from .judge import assess
from . import volume

LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"


def sources():
    files = [
        *sorted(HERE.glob("*.py")),
        HERE / "PROTOCOL.md",
        POLICY,
        OLD / "worker.py",
        OLD / "freeze.json",
        ROOT / "tests/test_mobile_room.py",
        c3.LOCK,
    ]
    c3.frozen()
    return {str(p.relative_to(ROOT)): c3.sha(p.read_bytes()) for p in files}


def clean():
    if c3.git("status", "--porcelain", "--", str(HERE), *sources()):
        raise ValueError("commit sources first")
    return c3.git("rev-parse", "HEAD")


def trial(folder, start, count, params, source, replay=False):
    files = {}

    def save(name, blob):
        files[name] = c3.artifact(folder / name, blob, replay)

    if params is None:
        params, search = volume.search()
        for name, blob in search.items():
            save(name, blob)
        scores = {}
    else:
        scores, blob = volume.compare(params, start + 100)
        save("volumes.csv", blob)
    results = []
    with dispatch() as command, channel(params) as step:
        for seed in range(start, start + count):
            for mode in MODES:
                plant = Mission(seed, mode, step, True)
                try:
                    row = plant.execute(command)
                    row["issues"] = assess(plant, row)
                    print(seed, mode, row["reason"], row["issues"], flush=True)
                    results.append(row)
                    if seed == start:
                        buf = io.BytesIO()
                        np.savez_compressed(
                            buf,
                            qpos=np.array([x for _, x in plant.frames]),
                            time=np.array([t for t, _ in plant.frames]),
                            rgb=np.array(plant.images),
                            xml=plant.xml,
                        )
                        save(mode + ".npz", buf.getvalue())
                finally:
                    plant.close()
    save(
        "records.jsonl.gz",
        gzip.compress(b"".join(c3.wire(r) + b"\n" for r in results), mtime=0),
    )
    save(
        "orders.csv",
        c3.csv_bytes(
            dict(
                seed=r["seed"],
                mode=r["mode"],
                closed=r["closed"],
                reason=r["reason"],
                issues=" ".join(r["issues"]),
                holder=r["holder"],
                moves=len(r["moves"]),
                max_mm=max((m["mm"] for m in r["moves"]), default=None),
                min_N=r["min_N"],
                seconds=r["seconds"],
                images=len(r["images"]),
                tips=len(r["volumes"]),
                starts=len(r["starts"]),
            )
            for r in results
        ),
    )
    report = dict(
        source=source,
        phase=folder.name,
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mujoco.__version__,
        files=dict(files),
        start=start,
        count=count,
        params=params,
        volume=scores,
        closed=sum(r["closed"] for r in results),
        passed=sum(not r["issues"] for r in results),
        total=len(results),
    )
    save("report.json", c3.document(report))
    print({k: v for k, v in report.items() if k != "files"})


def verify(phase):
    report = c3.load(HERE / phase / "report.json")
    for k, v in report["files"].items():
        if c3.sha((HERE / phase / k).read_bytes()) != v:
            raise ValueError(k)
    return report


def main(mode):
    src = sources()
    if mode == "development" and not LOCK.exists():
        return trial(HERE / mode, 68100, 1, None, clean())
    dev = verify("development")
    if mode == "freeze":
        if dev["passed"] != dev["total"]:
            raise ValueError("development failures")
        return c3.artifact(
            LOCK,
            c3.document(
                dict(
                    source=clean(),
                    files=src,
                    development=dev,
                    policy=c3.sha(c3.wire([src, dev["params"]])),
                )
            ),
            False,
        )
    lock = c3.load(LOCK)
    if src != lock["files"] or dev != lock["development"]:
        raise ValueError("MO2 inputs changed")
    if mode == "validate":
        c3.artifact(
            START,
            c3.document(
                dict(
                    source=clean(),
                    start=4500000000 + secrets.randbelow(100000000),
                    freeze=c3.sha(LOCK.read_bytes()),
                )
            ),
            False,
        )
    elif mode not in ("verify", "audit"):
        raise ValueError(mode)
    d = c3.load(START)
    if d["freeze"] != c3.sha(LOCK.read_bytes()):
        raise ValueError("freeze changed")
    if mode == "audit":
        trial(HERE / "development", 68100, 1, None, dev["source"], True)
    if mode != "verify":
        trial(
            HERE / "validation",
            d["start"],
            3,
            dev["params"],
            d["source"],
            mode == "audit",
        )
    v = verify("validation")
    if (v["start"], v["source"], v["params"]) != (
        d["start"],
        d["source"],
        dev["params"],
    ):
        raise ValueError("validation origin")


if __name__ == "__main__":
    main(sys.argv[1])
