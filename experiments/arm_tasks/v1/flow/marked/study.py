"""Paired arm orders with an independent, noisy socket fiducial channel."""

from concurrent.futures import ProcessPoolExecutor
import json
import random
import sys
from math import isfinite
from pathlib import Path
from unittest.mock import patch

from .. import orders
from ..recheck import study as blind
from ..study import arm, bench
from experiments.p0.v1.policies import markers

HERE = Path(__file__).resolve().parent
FREEZE = HERE / "freeze.json"
FAULTS = ("missing", "inconsistent", "range")


def sensor(seed, fixture, fault):
    """Environment side only. Simulate readings at the socket mouth, in mm."""
    if fault == "missing":
        return []
    if fault == "inconsistent":
        return [(0, 0), (1, 0), (0, 1)]
    if fault == "range":
        return [(6, 0)] * 3
    rng = random.Random(seed + 89173)
    offset = [p * 1000 + rng.uniform(-0.15, 0.15) for p in fixture.origin[:2]]
    reads = [[round(v + rng.uniform(-0.06, 0.06), 2) for v in offset] for _ in range(3)]
    reads[rng.randrange(3)][rng.randrange(2)] += rng.choice([-2.5, 2.5])
    return reads


def register(readings):
    xy = markers.register(readings)
    if xy is None or not all(isfinite(p) and abs(p) <= 4.1 for p in xy):
        return None
    return tuple(p / 1000 for p in xy)


def probe(seed, fault=None):
    with bench.dock.fixture("dock", seed, "combined") as fixture:
        reads = sensor(seed, fixture, fault)
        cue = register(reads)
        if cue is None:
            return dict(
                ok=False,
                reason="unregistered",
                readings=reads,
                steps=fixture.steps,
                moves=[],
            )
        fixture.cue = cue
        with bench.dock.sandbox((HERE / "probe.py").read_bytes()) as channel:
            result, moves = bench.dock.trial(fixture, channel)
        return dict(
            result,
            ok=bool(result["success"]),
            readings=reads,
            registered_m=cue,
            moves=moves,
        )


def run(job):
    variant, *spec = job
    if variant == "blind":
        row = blind.run(spec)
    elif variant == "sensor":
        group, name, mode, seed = spec
        with bench.development():
            r = probe(seed, mode)
        row = dict(
            group=group,
            name=name,
            mode=mode,
            seed=seed,
            result=r,
            ok=r["reason"] == "unregistered" and r["steps"] == 0 and not r["moves"],
        )
    else:
        with patch.object(orders, "pin", probe):
            row = blind.first.run(spec)
    return dict(variant=variant, **row)


def signature():
    info = blind.signature()
    for path in [
        *HERE.glob("*.py"),
        HERE / "PROTOCOL.md",
        blind.HERE / "validation/summary.json",
    ]:
        info["files"][str(path.relative_to(arm.ROOT))] = arm.digest(path)
    return info


def jobs(stage):
    if stage == "regression":
        return [
            ("marked", r["group"], r["name"], r["mode"], r["seed"])
            for loc in (blind.first.HERE, blind.HERE)
            for r in json.loads((loc / "validation/summary.json").read_text())
            if not r["ok"]
        ]
    cases = list(blind.first.cases())
    normal = [
        case
        for case in cases
        if case[0] == "P0" or (case[0] == "P1" and case[2] in orders.LAYOUTS)
    ]
    val = stage == "validation"
    if val:
        cases += normal * 2
    cases += [("pin", "marker", fault) for fault in FAULTS]
    seeds = (
        random.Random(arm.digest(FREEZE)).sample(
            range(2100000000, 3100000000), len(cases)
        )
        if val
        else range(101, 101 + len(cases))
    )
    for_pair = []
    for case, seed in zip(cases, seeds, strict=True):
        for_pair.append(("sensor" if case[0] == "pin" else "marked", *case, seed))
        if val and case in normal:
            for_pair.append(("blind", *case, seed))
    return for_pair


def main(stage, folder):
    info = signature()
    if arm.git("status", "--porcelain", "--", *info["files"]):
        raise RuntimeError("uncommitted inputs")
    if stage == "freeze":
        rows = json.loads((folder / "rows.json").read_text())
        if (
            json.loads((folder / "meta.json").read_text())["inputs"] != info
            or not all(r["ok"] for r in rows)
            or [
                tuple(r[k] for k in ("variant", "group", "name", "mode", "seed"))
                for r in rows
            ]
            != jobs("development")
        ):
            raise RuntimeError("development incomplete")
        arm.write(
            FREEZE,
            dict(
                inputs=info,
                commit=arm.git("rev-parse", "HEAD"),
                development=folder.name,
                rows=arm.digest(folder / "rows.json"),
            ),
        )
        return
    if stage == "validation":
        frozen = json.loads(FREEZE.read_text())
        if (
            info != frozen["inputs"]
            or arm.git("status", "--porcelain", "--", str(FREEZE))
            or arm.digest(HERE / frozen["development"] / "rows.json") != frozen["rows"]
        ):
            raise RuntimeError("changed inputs")
    elif stage not in ("development", "regression"):
        raise ValueError(stage)
    cases = jobs(stage)
    folder.mkdir(parents=True, exist_ok=False)
    arm.write(
        folder / "meta.json",
        dict(stage=stage, jobs=cases, inputs=info, **bench.stamp()),
    )
    summary = []
    with ProcessPoolExecutor(6) as pool, (folder / "rows.json").open("x") as f:
        f.write("[\n")
        for row in pool.map(run, cases):
            if summary:
                f.write(",\n")
            json.dump(row, f, default=lambda o: o.item(), allow_nan=False)
            f.flush()
            summary.append({k: v for k, v in row.items() if k != "result"})
            if not row["ok"]:
                print(summary[-1], row["result"].get("stop"), flush=True)
        f.write("\n]\n")
    if signature() != info:
        raise RuntimeError("changed inputs")
    arm.write(folder / "summary.json", summary)
    print(stage, len(summary), sum(r["ok"] for r in summary))


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
