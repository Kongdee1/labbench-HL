"""Generate paired order results, full-rate metrics and decimated viewer traces."""

import csv
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
import os
import platform
import subprocess
import sys

import mujoco
import numpy as np

from model import HERE, CONFIG
from run import plans, solve

BASE = HERE.parent / "island_v1"
INPUTS = [
    "PROTOCOL.md",
    "plan.js",
    "commands.js",
    "model.py",
    "run.py",
    "speed.py",
    "batch.py",
    "../../../library/assemblies/island-b-v2.json",
    "../../../library/assemblies/island-b-v1.json",
    "../../../library/parts/v1.json",
    "../../../library/contact-v2.json",
    "../island_v1/engine.js",
    "../island_v1/service.js",
    "../island_v1/checks.json",
    "../island_v1/grip.json",
    "../v3/checks.json",
    "../v3/traces.json",
]
GROUPS = [(mu, dt) for dt in (0.001, 0.0005) for mu in (0.58, 0.15)]


def write(name, data):
    (HERE / name).write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def summary(rows):
    def group(mu, dt):
        items = [r for r in rows if r["dt"] == dt and r["mu"] == mu]
        result = dict(
            mu=mu,
            dt=dt,
            count=len(items),
            passed=sum(r["passed"] for r in items),
            samples=sum(r["samples"] for r in items),
        )
        for field in ["duration", "rawDuration", "distance", "bottleDistance", "legs", "handoffs"]:
            result[field] = sum(r[field] for r in items) / len(items)
        for field in [
            "maxTilt",
            "maxCarrierTilt",
            "maxOffset",
            "peakHook",
            "finalError",
            "headError",
            "unsupportedSteps",
        ]:
            result[field] = max(r[field] for r in items)
        for field in ["minHook", "towerGap", "nozzleGap"]:
            result[field] = min(r[field] for r in items)
        return result

    groups = [group(*params) for params in GROUPS]
    sensitivity = []
    for r in rows:
        if r["dt"] == 0.001:
            other = next(
                s for s in rows if all(r[k] == s[k] for k in ["id", "f", "mu"]) and s["dt"] == 0.0005
            )
            sensitivity.append(
                dict(
                    agreement=r["passed"] == other["passed"],
                    **{
                        k: abs(r[k] - other[k])
                        for k in ["finalError", "maxTilt", "peakHook", "bottleDistance", "towerGap"]
                    },
                )
            )
    return dict(
        groups=groups,
        stepPairs=len(sensitivity),
        disagreements=sum(not x["agreement"] for x in sensitivity),
        worstChange={k: max(r[k] for r in sensitivity) for k in sensitivity[0] if k != "agreement"},
    )


def compare(rows):
    archive = json.loads((BASE / "checks.json").read_text())
    v3 = json.loads((HERE.parent / "v3/checks.json").read_text())["runs"]
    by_key = {(r["id"], r["f"]): r for r in archive["rows"]}
    assert len(rows) == len(by_key) == 15
    data = []
    for r in rows:
        old = by_key[r["id"], r["f"]]
        assert old["dose"] == r["dose"] == 8 and r["to"] == old["to"]
        item = v3[old["fleet"]["index"]]
        assert (
            item["id"] == r["id"]
            and item["f"] == r["f"]
            and item["duration"] == old["fleet"]["rawDuration"]
        )
        row = {k: r[k] for k in ("id", "f", "to", "dose")}
        row["v3_index"] = old["fleet"]["index"]
        for side, record in [("v2", r), ("v1", old["island"]), ("fleet", old["fleet"])]:
            assert abs(record["duration"] - record["rawDuration"] - 14.9) < 1e-7
            for field in [
                "passed",
                "duration",
                "rawDuration",
                "distance",
                "bottleDistance",
                "legs",
                "handoffs",
            ]:
                row[side + "_" + field] = record[field]
        for side, record in [("v1", old["island"]), ("fleet", old["fleet"])]:
            row["delta_s_vs_" + side] = r["duration"] - record["duration"]
        data.append(row)
    with (HERE / "comparison.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        for row in data:
            writer.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()})
    return dict(
        v1=archive["summary"]["island"],
        fleet=archive["summary"]["fleet"],
        **{k: sum(d[k] for d in data) / len(data) for k in ["delta_s_vs_v1", "delta_s_vs_fleet"]},
    )


def execute(params):
    return solve(*params)


def main():
    orders = plans()
    inputs = {p: hashlib.sha256((HERE / p).read_bytes()).hexdigest() for p in INPUTS}
    metadata = dict(
        model=CONFIG["id"],
        status="provisional",
        baseline="db351fb",
        protocol="c7bb99c",
        python=platform.python_version(),
        mujoco=mujoco.__version__,
        numpy=np.__version__,
        node=subprocess.check_output(["node", "--version"], text=True).strip(),
        randomSeed=None,
        units="s, rad (tilt in degrees), mm, mL, N, N m",
        tracePeriod=0.04,
        sha256=inputs,
        traceLayout="delta int32 little-endian, gzip+base64. See run.py encode and replay.js",
    )
    runs, traces = [], []
    jobs = [(q, mu, dt) for mu, dt in GROUPS for q in orders]
    with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as pool:
        for result, trace in pool.map(execute, jobs):
            runs.append(result)
            traces.append(trace)
            print(
                len(runs),
                result["id"],
                result["f"],
                result["mu"],
                result["dt"],
                result["failures"],
                flush=True,
            )
        probes = list(pool.map(execute, [(q, 0.15, 0.001, True) for q in orders if q["f"] == 4]))
    probes, blocked = zip(*probes)
    write("blocked.json", blocked)
    metadata["blockedSHA256"] = hashlib.sha256((HERE / "blocked.json").read_bytes()).hexdigest()
    assert inputs == {p: hashlib.sha256((HERE / p).read_bytes()).hexdigest() for p in INPUTS}
    metrics = summary(runs)
    metrics["comparison"] = compare(runs[:15])
    write("traces.json", traces)
    metadata["tracesSHA256"] = hashlib.sha256((HERE / "traces.json").read_bytes()).hexdigest()
    write("checks.json", dict(metadata=metadata, summary=metrics, runs=runs, probes=probes))
    print(json.dumps(metrics, indent=2))
    if any(not r["passed"] for r in runs) or not all(
        p["contacts"] and "obstruction" in p["contacts"][0]["pair"] for p in probes
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
