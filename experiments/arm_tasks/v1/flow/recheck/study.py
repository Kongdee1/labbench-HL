"""Run the same order checks with only the station pin policy substituted."""

from concurrent.futures import ProcessPoolExecutor
import json
import random
import sys
from pathlib import Path
from unittest.mock import patch
from .. import study as first, orders
from ..study import arm, bench

HERE = Path(__file__).resolve().parent
FREEZE = HERE / "freeze.json"


def probe(seed):
    with (
        bench.dock.sandbox((HERE / "probe.py").read_bytes()) as channel,
        bench.dock.fixture("dock", seed, "combined") as fixture,
    ):
        result, moves = bench.dock.trial(fixture, channel)
    return dict(result, ok=bool(result["success"]), moves=moves)


def run(job):
    with patch.object(orders, "pin", probe):
        return first.run(job)


def signature():
    info = first.signature()
    for f in (
        *HERE.glob("*.py"),
        HERE / "PROTOCOL.md",
        first.HERE / "validation/summary.json",
    ):
        info["files"][str(f.relative_to(arm.ROOT))] = arm.digest(f)
    return info


def main(stage, folder):
    info = signature()
    if arm.git("status", "--porcelain", "--", *info["files"]):
        raise ValueError("uncommitted inputs")
    jobs = [(*case, i) for i, case in enumerate(first.cases(), 101)]
    if stage == "regression":
        rows = json.loads((first.HERE / "validation/summary.json").read_text())
        jobs = [
            (r["group"], r["name"], r["mode"], r["seed"]) for r in rows if not r["ok"]
        ]
    elif stage == "freeze":
        rows = json.loads((folder / "rows.json").read_text())
        if (
            json.loads((folder / "meta.json").read_text())["inputs"] != info
            or not all(r["ok"] for r in rows)
            or [tuple(r[k] for k in ("group", "name", "mode", "seed")) for r in rows]
            != jobs
        ):
            raise ValueError("development incomplete")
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
    elif stage == "validation":
        frozen = json.loads(FREEZE.read_text())
        if (
            frozen["inputs"] != info
            or arm.git("status", "--porcelain", "--", str(FREEZE))
            or frozen["rows"] != arm.digest(HERE / frozen["development"] / "rows.json")
        ):
            raise ValueError("changed inputs")
        seeds = random.Random(arm.digest(FREEZE)).sample(
            range(10**9, 2 * 10**9), len(jobs)
        )
        jobs = [(*case, i) for case, i in zip(first.cases(), seeds, strict=True)]
    elif stage != "development":
        raise ValueError(stage)
    folder.mkdir(parents=True, exist_ok=False)
    arm.write(
        folder / "meta.json", dict(stage=stage, jobs=jobs, inputs=info, **bench.stamp())
    )
    with ProcessPoolExecutor(5) as pool:
        rows = list(pool.map(run, jobs))
    if signature() != info:
        raise ValueError("changed inputs")
    with (folder / "rows.json").open("x") as f:
        json.dump(rows, f, default=lambda o: o.item(), allow_nan=False)
        f.write("\n")
    arm.write(
        folder / "summary.json",
        [{k: v for k, v in r.items() if k != "result"} for r in rows],
    )
    print(
        stage,
        len(rows),
        [(r["name"], r["mode"], r["result"]["stop"]) for r in rows if not r["ok"]],
    )


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
