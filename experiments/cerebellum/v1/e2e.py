"""整单验证：八个技能串成一张 QP1 工单，逐种装置故障核对它停在哪一步。"""

import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import freeze
from .order import run

HERE = Path(__file__).parent

# 每种装置故障预期整张单的结果：failed 动作被拦下，uncertain 结果不可信。
CASES = [
    ({}, "done"),
    ({"pierce": "hard-septum"}, "done"),
    ({"meter": "viscous"}, "done"),
    ({"thermal": "weak-heater"}, "done"),
    ({"level": "foam"}, "done"),
    ({"pierce": "no-septum"}, "failed"),
    ({"pierce": "double-septum"}, "failed"),
    ({"pierce": "rim-hit"}, "failed"),
    ({"meter": "clot"}, "failed"),
    # 换算系数偏了，动作本身做完了，是独立称量不认：按契约这是 uncertain 而不是 failed。
    # 原先预期写的是 failed，第一轮之后改正，并在 README 里写明改过。
    ({"meter": "bad-gain"}, "uncertain"),
    ({"meter": "hanging-drop"}, "uncertain"),
    ({"meter": "dead-scale"}, "uncertain"),
    ({"mix": "stall"}, "failed"),
    ({"thermal": "stuck-heater"}, "failed"),
    ({"thermal": "stuck-sensor"}, "failed"),
    ({"seal": "leak"}, "failed"),
    ({"seal": "open-valve"}, "failed"),
    ({"rinse": "dirty-water"}, "failed"),
    ({"curve": "no-light"}, "uncertain"),
    ({"curve": "lost-cycles"}, "uncertain"),
]


def _one(job):
    index, seed = job
    devices, want = CASES[index]
    out, bench = run(devices=devices, seed=seed)
    stops = [r for r in bench.runs if r["status"] != "done"]
    return {
        "case": json.dumps(devices, sort_keys=True), "want": want, "seed": seed,
        "status": out.status, "reason": out.reason, "pass": out.status == want,
        "skill_runs": len(bench.runs), "retries": sum(1 for r in bench.runs if r.get("attempt")),
        "first_stop": stops[0]["group"] if stops else "", "hours": round(bench.seconds / 3600, 3),
    }


def main(start=9_000_000, normal=100, each=20, workers=4):
    freeze.check(HERE / "freeze.json")
    jobs = [(i, start + j) for i in range(len(CASES))
            for j in range(normal if i == 0 else each)]
    with ProcessPoolExecutor(workers) as pool:
        rows = list(pool.map(_one, jobs, chunksize=2))
    cells = {}
    for r in rows:
        cell = cells.setdefault(r["case"], {"want": r["want"], "n": 0, "pass": 0,
                                           "status": Counter(), "reasons": Counter(),
                                           "hours": 0.0, "retries": 0})
        cell["n"] += 1
        cell["pass"] += r["pass"]
        cell["status"][r["status"]] += 1
        cell["reasons"][r["reason"]] += 1
        cell["hours"] += r["hours"]
        cell["retries"] += r["retries"]
    out = {
        "seeds": [start, start + max(normal, each)],
        "orders": len(rows),
        "pass": sum(r["pass"] for r in rows),
        "cells": {k: {**v, "status": dict(v["status"]), "reasons": dict(v["reasons"]),
                      "hours": round(v["hours"] / v["n"], 3)} for k, v in cells.items()},
    }
    (HERE / "e2e.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    return out


if __name__ == "__main__":
    import sys
    out = main(*(int(a) for a in sys.argv[1:]))
    print(out["pass"], "/", out["orders"])
    for case, cell in out["cells"].items():
        flag = "" if cell["pass"] == cell["n"] else "  <-"
        print(f"{case:34}{cell['want']:10}{cell['pass']:4}/{cell['n']} {cell['status']} "
              f"{cell['hours']}h retries={cell['retries']}{flag}")
