"""Separate mixed-order study, public cases only."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import random
import sys
from .. import study as arm
from .orders import p0, p1, orders, receipt, bench, LAYOUTS, BLOCK, audit

HERE = Path(__file__).resolve().parent
FREEZE = HERE / "freeze.json"


def signature():
    info = bench.fingerprint(["receipt", "probe", "markers"])
    info["files"].update(arm.signatures())
    for path in [
        *HERE.glob("*.py"),
        HERE / "PROTOCOL.md",
        arm.ROOT / "library/instruments/v1.json",
        arm.ROOT / "experiments/contact/v6/parameters.json",
        *[
            arm.ROOT / "experiments/p1/v1" / n
            for n in ("device.py", "mass.py", "policies/adaptive.py")
        ],
        *(arm.ROOT / "experiments/contact/v6").glob("*.py"),
        *(arm.ROOT / "experiments/contact/v7").glob("*.py"),
    ]:
        info["files"][str(path.relative_to(arm.ROOT))] = arm.digest(path)
    return info


def cases():
    yield from (("P0", name, bench.FAULTS[i % 5]) for i, name in enumerate(bench.NAMES))
    yield from (("P1", "box", mode) for mode in (*LAYOUTS, *BLOCK))
    yield from (("wire", "ep15", mode) for mode in bench.FAULTS)


def run(job):
    group, name, mode, seed = job
    if group == "wire":
        result = orders.execute(
            seed, name, mode, receipt.decide, lambda _: dict(ok=True)
        )
        ok = result["ok"]
    else:
        with bench.development():
            result = p0(seed, name, mode) if group == "P0" else p1(seed, mode)
        ok = result["ok"] if group == "P0" else audit(result, mode)
    return dict(group=group, name=name, mode=mode, seed=seed, ok=ok, result=result)


def main(stage, folder):
    inputs = signature()
    if arm.git("status", "--porcelain", "--", *inputs["files"]):
        raise RuntimeError("dirty inputs")
    if stage == "freeze":
        info = json.loads((folder / "meta.json").read_text())
        rows = bench.read(folder / "rows.jsonl.gz")
        if (
            info["stage"] != "development"
            or inputs != info["inputs"]
            or not all(r["ok"] for r in rows)
            or [tuple(r[k] for k in ("group", "name", "mode", "seed")) for r in rows]
            != [(*case, i) for i, case in enumerate(cases(), 101)]
        ):
            raise RuntimeError("incomplete development")
        arm.write(
            FREEZE,
            dict(
                inputs=inputs,
                commit=arm.git("rev-parse", "HEAD"),
                development=folder.name,
                rows=arm.digest(folder / "rows.jsonl.gz"),
            ),
        )
        return
    if stage == "validation":
        freeze = json.loads(FREEZE.read_text())
        if (
            inputs != freeze["inputs"]
            or arm.git("status", "--porcelain", "--", str(FREEZE))
            or arm.digest(HERE / freeze["development"] / "rows.jsonl.gz")
            != freeze["rows"]
        ):
            raise RuntimeError("changed inputs")
        seeds = random.Random(arm.digest(FREEZE)).sample(
            range(10**7, 10**9), len(list(cases()))
        )
    elif stage == "development":
        seeds = range(101, 101 + len(list(cases())))
    else:
        raise ValueError(stage)
    jobs = [(*case, i) for case, i in zip(cases(), seeds, strict=True)]
    folder.mkdir(parents=True, exist_ok=False)
    arm.write(
        folder / "meta.json",
        dict(stage=stage, inputs=inputs, jobs=jobs, **bench.stamp()),
    )
    import gzip

    with (
        ProcessPoolExecutor(5) as pool,
        (folder / "rows.jsonl.gz").open("xb") as f,
        gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as stream,
    ):
        for row in pool.map(run, jobs):
            print(
                row["group"],
                row["name"],
                row["mode"],
                row["ok"],
                row["result"]["stop"],
                flush=True,
            )
            stream.write(
                (
                    json.dumps(row, allow_nan=False, default=lambda o: o.item()) + "\n"
                ).encode()
            )
    if signature() != inputs:
        raise RuntimeError("changed inputs")
    arm.write(
        folder / "summary.json",
        [
            {k: v for k, v in r.items() if k != "result"}
            for r in bench.read(folder / "rows.jsonl.gz")
        ],
    )


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
