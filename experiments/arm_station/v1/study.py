"""Run public orders. Development, frozen validation and controls have separate records."""

from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
import random
import sys
import subprocess

from . import checks, orders, instruments, policy, handling as h
from .orders import HERE, marked, meter
from experiments.arm_tasks.v1 import study as base

ROOT = base.ROOT
FREEZE = HERE / "freeze.json"


def inputs():
    info = marked.signature()
    files = info["files"]
    files.update(meter.signatures())
    for p in [
        *HERE.glob("*.py"),
        HERE / "PROTOCOL.md",
        HERE / "recipes.mjs",
        meter.HERE / "validation/rows.jsonl.gz",
    ]:
        files[str(p.relative_to(ROOT))] = base.digest(p)
    info.update(node=subprocess.check_output(["node", "-v"], text=True).strip())
    return info


def jobs(stage):
    validation = stage == "validation"
    specs = [
        (g, "normal", 0.002)
        for g in orders.GROUPS
        for _ in range(8 if validation else 1)
    ]
    specs.extend(("water", key, 0.002) for key in (*orders.FAULTS, *orders.RECOVER))
    specs += [("water", "half", 0.001), ("water", "loaded", 0.002)]
    rng = random.Random(base.digest(FREEZE)) if validation else random.Random(512)
    return [
        (*job, seed)
        for job, seed in zip(
            specs,
            rng.sample(
                range(1000000, 2000000000) if validation else range(100, 5000),
                len(specs),
            ),
            strict=True,
        )
    ]


def residue():
    prior = [r for r in meter.read(meter.HERE / "validation") if r["fault"] == "blind"]
    comparisons = []
    for i, r in enumerate(prior):
        check = instruments.clean(500 + i, r["name"], r["foreign_mg"], "trace")
        comparisons.append(
            dict(
                name=r["name"],
                old_false_release=r["false_release"],
                old_mg=r["foreign_mg"],
                new=check,
            )
        )
    levels = []
    for mg in (0, 0.003, 0.010, 0.015, 0.02, 0.04, 0.08, 0.1):
        rejected = sum(
            policy.screening(instruments.inspect(seed, "control", mg), "control")
            != "clear"
            for seed in range(100)
        )
        levels.append(dict(mg=mg, n=100, rejected=rejected))
    return dict(legacy=comparisons, levels=levels)


def status(r):
    mode = r["mode"]
    if mode == "loaded":
        return all(x["ok"] for x in r["stress"])
    if mode not in orders.FAULTS:
        return not r["stop"] and r["closed"] and not checks.audit(r)
    stage = orders.FAULTS[mode]
    i = -1 if stage in ("reserve", "dock") else int(mode in orders.SECOND)
    expected = ["reserve", "dock"]
    if i >= 0:
        expected += list(checks.SEQUENCE) * i + list(
            checks.SEQUENCE[: checks.SEQUENCE.index(stage) + 1]
        )
    elif stage == "reserve":
        expected = expected[:1]
    log = r["log"]
    return (
        not r["closed"]
        and r["stop"] == stage
        and [e["action"] for e in log] == expected
        and all(e["ok"] for e in log[:-1])
        and not log[-1]["ok"]
        and log[-1]["i"] == i
        and len(r["history"]) == max(0, i)
    )


def worker(job):
    group, mode, dt, seed = job
    if mode == "loaded":
        arm = h.Carriers(seed, dt)
        stress = []
        for i, volume in enumerate((25000, 45000, 50000)):
            mg = volume * 0.9982
            before = arm.leg(i, False)
            arm.fill(i, mg)
            leg = arm.leg(i, True, volume)
            stress.append(
                dict(
                    before=before,
                    leg=leg,
                    ok=leg["clearance_mm"] > 0
                    and leg["tilt_deg"] <= 5
                    and abs(leg["retained_mg"] - mg) < 0.001,
                )
            )
        stress.append(
            dict(
                challenge="overfill",
                ok=not policy.transport_permit(True, 0, 61000, 0.9982),
            )
        )
        stress.append(
            dict(
                challenge="unlatched",
                ok=not policy.transport_permit(False, 0, 500, 0.9982),
            )
        )
        r = dict(group=group, mode=mode, dt=dt, seed=seed, stress=stress)
    else:
        r = orders.execute(group, seed, mode, dt)
        if r["closed"]:
            r["audit"] = checks.audit(r)
    r["ok"] = status(r)
    return r


def read(folder):
    with gzip.open(folder / "rows.jsonl.gz", "rt") as f:
        return [json.loads(line) for line in f]


def main(stage, folder):
    info = inputs()
    if base.git("status", "--porcelain", "--", *info["files"]):
        raise ValueError("dirty inputs")
    if stage == "freeze":
        rows = read(folder)
        meta = json.loads((folder / "meta.json").read_text())
        if (
            meta["stage"] != "development"
            or meta["inputs"] != info
            or [(r["group"], r["mode"], r["dt"], r["seed"]) for r in rows]
            != jobs("development")
            or not all(status(r) for r in rows)
        ):
            raise ValueError("development incomplete")
        base.write(
            FREEZE,
            dict(
                inputs=info,
                commit=base.git("rev-parse", "HEAD"),
                development=folder.name,
                rows=base.digest(folder / "rows.jsonl.gz"),
            ),
        )
        return
    if stage == "validation":
        frozen = json.loads(FREEZE.read_text())
        if (
            frozen["inputs"] != info
            or base.git("status", "--porcelain", "--", str(FREEZE))
            or base.digest(HERE / frozen["development"] / "rows.jsonl.gz")
            != frozen["rows"]
        ):
            raise ValueError("changed inputs")
    elif stage != "development":
        raise ValueError(stage)
    cases = jobs(stage)
    folder.mkdir(parents=True, exist_ok=False)
    base.write(
        folder / "meta.json",
        dict(
            stage=stage, jobs=cases, inputs=info, commit=base.git("rev-parse", "HEAD")
        ),
    )
    base.write(folder / "residue.json", residue())
    summary = []
    with (
        ProcessPoolExecutor(6) as pool,
        (folder / "rows.jsonl.gz").open("xb") as stream,
        gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as f,
    ):
        for r in pool.map(worker, cases):
            f.write(
                (json.dumps(r, allow_nan=False, ensure_ascii=False) + "\n").encode()
            )
            f.flush()
            s = {k: v for k, v in r.items() if k not in ("log", "stress")}
            print(len(summary) + 1, s, flush=True)
            summary.append(s)
    if inputs() != info:
        raise ValueError("changed inputs")
    base.write(folder / "summary.json", summary)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
