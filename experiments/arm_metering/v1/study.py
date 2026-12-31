"""Public simulation only. Keep instrument readings separate from scoring truth."""

from collections import Counter
from pathlib import Path
import gzip
import json
import random
import subprocess
import sys

from experiments.arm_tasks.v1 import study as base
from experiments.p1.v1.policies import adaptive
from .motion import Station

HERE = Path(__file__).resolve().parent
ROOT = base.ROOT
FREEZE = HERE / "freeze.json"
WEIGH = ("bias", "gain", "stale", "identity", "no_ref", "contact")
STOPS = {
    "wrong": "工具或批次不匹配",
    "lot": "工具或批次不匹配",
    "unlock": "锁紧未确认",
    "dirty": "检测到异物残留",
    "prior": "接触记录异常 · 隔离",
    "used": "枪头使用记录异常",
    "fine": "双称不符 · 隔离",
    "drift": "双称不符 · 隔离",
    "spill": "在途质量不符",
    "blocked": "归位槽被占",
    "grip": "活塞未夹紧 · 隔离",
    "restrict": "负压超限 · 禁止转移",
    "unsealed": "阀位异常 · 原位隔离",
    "purge": "清理后隔离 · 等待复检",
}


def signatures():
    files = base.signatures()
    for p in [
        *HERE.glob("*.py"),
        HERE / "orders.mjs",
        HERE / "PROTOCOL.md",
        Path(adaptive.__file__),
        *[
            ROOT / "experiments/t03_water" / p
            for p in (
                "v4/engine.js",
                "v5/engine.js",
                "v5/verify.py",
                "v5/flow.js",
                "v5/policy.js",
                "package.json",
            )
        ],
    ]:
        files[str(p.relative_to(ROOT))] = base.digest(p)
    return files


def noise(seed):
    if not seed:
        return {}
    u = random.Random(seed).uniform
    return dict(
        fill=u(0.96, 1),
        flow=u(0.96, 1.04),
        wetting=u(0.7, 1.3),
        tool=0.18,
        fine=0.03,
        phase=u(0, 6.283185307179586),
    )


def plans(seeds):
    jobs = [dict(seed=i, noise=noise(i)) for i in seeds]
    return json.loads(
        subprocess.check_output(
            ["node", "orders.mjs"], cwd=HERE, input=json.dumps(jobs), text=True
        )
    )


def packets(name, seed, tare, net, fault):
    """Simulated instrument only. Noisy 0.1 mg readings, independent 10 g checks."""
    rng = random.Random(f"{name}-{seed}")

    def read(mg):
        scale = 1.003 if fault == "gain" else 1
        return [round(mg * scale + rng.uniform(-0.08, 0.08), 1) for _ in range(12)]

    return [
        dict(
            item="other" if fault == "identity" else name,
            channel=i,
            tare_clear=True,
            contact=fault == "contact",
            overload=False,
            age_s=1 if fault == "stale" else 0.1,
            tare=read(tare),
            gross=read(tare + net + (5 if i and fault == "bias" else 0)),
            reference=[] if fault == "no_ref" else read(tare + 10000),
        )
        for i in range(2)
    ]


def release(readings, name, target):
    values = adaptive.weigh(readings, name, target)
    return (
        values
        if values and all(abs(v - target) <= 0.002 * target for v in values)
        else None
    )


def audit(case, station):
    name, seed, fault = case["name"], case["seed"], case["fault"]
    f = case["final"]
    target = case["c"]["target"]
    events = case["events"]
    motion = station.check(case)
    checks = [e["delta"] for e in events if e["kind"] == "compare"]
    imbalance = max(abs(sum(e["mg"]) - case["initial"]) for e in events)
    commands = [e["command_uL"] for e in events if "command_uL" in e]
    accepted = case["accepted"] and motion["ok"]
    tare = 24000 if case["tube"] else 52000
    feed = (
        packets(name, seed, tare, f["cup"] + f["foreign"], "normal") if accepted else []
    )
    values = release(feed, name, target)
    # Truth is used only after the release decision.
    passed = bool(values)
    valid = bool(
        case["truth"]
        and checks
        and len(checks) == case["doses"]
        and max(map(abs, checks)) <= 1.6
        and imbalance <= 0.001
        and abs(f["cup"] - target) <= target * 0.002 + 1e-10
        and not f["mounted"]
        and not f["tip"]
        and not f["spill"]
        and not f["foreign"]
        and not f["load"]
        and events[-1]["kind"] == "finish"
    )
    expected = STOPS.get(fault)
    if fault == "used" and case["powder"]:
        expected = STOPS["dirty"]
    if fault == "none":
        ok = passed and valid
    elif fault in ("short", "blind"):
        ok = motion["ok"] and (
            valid if passed else bool(case["reason"] and not case["accepted"])
        )
    else:
        ok = (
            motion["ok"]
            and not case["accepted"]
            and expected == case["reason"]
            and events[-1]["kind"] == "stop"
        )
    row = dict(
        name=name,
        seed=seed,
        fault=fault,
        ok=ok,
        accepted=passed,
        false_release=passed and not valid,
        reason=case["reason"]
        or ("motion" if not motion["ok"] else "ok" if values else "weigh"),
        target_mg=target,
        cup_mg=f["cup"],
        reading_mg=f["reading"],
        max_delta_mg=max(map(abs, checks), default=None),
        balance_error_mg=imbalance,
        waste_mg=f["waste"],
        spill_mg=f["spill"],
        foreign_mg=f["foreign"],
        min_command_uL=min(commands, default=None),
        trips=case["trips"],
        doses=case["doses"],
        seconds=f["t"],
        motion=motion,
        verification_mg=values,
        packets=feed,
        noise=case["noise"],
    )
    if fault == "none" and seed == 0:
        row["events"] = events
        row["challenges"] = {}
        for key in WEIGH:
            test = packets(name, seed, tare, f["cup"], key)
            row["challenges"][key] = dict(
                rejected=release(test, name, target) is None, packets=test
            )
    return row


def summary(rows):
    return {
        k: dict(
            Counter(
                (
                    "false_release"
                    if r["false_release"]
                    else "accepted"
                    if r["accepted"]
                    else "rejected"
                )
                if r["ok"] or r["false_release"]
                else "failure"
                for r in rows
                if r["fault"] == k
            )
        )
        for k in sorted(set(r["fault"] for r in rows))
    }


def read(folder):
    with gzip.open(folder / "rows.jsonl.gz", "rt") as f:
        return [json.loads(line) for line in f]


def main(stage, folder):
    files = signatures()
    if base.git("status", "--porcelain", "--", *files):
        raise ValueError("uncommitted inputs")
    if stage == "freeze":
        meta = json.loads((folder / "meta.json").read_text())
        rows = read(folder)
        normal = [r for r in rows if r["fault"] == "none"]
        if (
            meta["files"] != files
            or meta["stage"] != "development"
            or len(normal) != 20
            or any(not r["ok"] for r in rows if r["fault"] not in ("blind", "short"))
            or not all(
                test["rejected"]
                for r in normal
                for test in r.get("challenges", {}).values()
            )
        ):
            raise ValueError("incomplete development")
        base.write(
            FREEZE,
            dict(
                files=files,
                commit=base.git("rev-parse", "HEAD"),
                development=folder.name,
                rows=base.digest(folder / "rows.jsonl.gz"),
            ),
        )
        return
    if stage == "validation":
        frozen = json.loads(FREEZE.read_text())
        if (
            frozen["files"] != files
            or base.git("status", "--porcelain", "--", str(FREEZE))
            or base.digest(HERE / frozen["development"] / "rows.jsonl.gz")
            != frozen["rows"]
        ):
            raise ValueError("changed inputs")
        seeds = [
            0,
            *random.Random(base.digest(FREEZE)).sample(range(1000000, 2000000000), 20),
        ]
    elif stage == "development":
        seeds = [0, 1, 2, 3]
    else:
        raise ValueError(stage)
    folder.mkdir(parents=True, exist_ok=False)
    meta = base.meta()
    meta.update(
        files=files,
        stage=stage,
        seeds=seeds,
        node=subprocess.check_output(["node", "-v"], text=True).strip(),
    )
    base.write(folder / "meta.json", meta)
    payload = plans(seeds)
    station = Station(payload["layout"])
    rows = []
    with (
        (folder / "rows.jsonl.gz").open("xb") as stream,
        gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as f,
    ):
        for case in payload["runs"]:
            r = audit(case, station)
            rows.append(r)
            f.write(
                (json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n").encode()
            )
            if not r["ok"] and r["fault"] != "blind":
                print(
                    r["name"],
                    r["seed"],
                    r["fault"],
                    r["reason"],
                    r["motion"],
                    flush=True,
                )
    if signatures() != files:
        raise ValueError("changed inputs")
    base.write(folder / "summary.json", summary(rows))
    print(summary(rows))


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
