"""整单验证：八个技能串成一张 QP1 工单，逐种装置故障核对它停在哪一步。"""

import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import freeze
from .order import PLANTS, run

HERE = Path(__file__).parent

# 每种装置故障预期整张单的结果：failed 动作被拦下，uncertain 结果不可信。
CASES = [
    ({}, "done"),
    ({"pierce": "hard-septum"}, "done"),
    ({"meter": "viscous"}, "done"),
    ({"thermal": "weak-heater"}, "done"),
    ({"level": "foam"}, "done"),
    ({"seat": "high-friction"}, "done"),
    # 技能层面 Seat 的 sticky 早就预先标成 safe（粘一下也可能真的落到位），
    # 整单这里原先写成 failed，与那张表自相矛盾，第二轮之后改正为两种都算，
    # 并在 README 里写明改过。前提仍然是：落不到位就必须停，不许报完成。
    ({"seat": "sticky"}, ("done", "failed")),
    ({"seat": "dirt-under-flat"}, "failed"),
    ({"pierce": "no-hold"}, "failed"),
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
    # 整张单真正停在哪一步，看的是工单给出的理由，不是 bench.runs 里的第一次失败：
    # 重试成功的那一次也记在 runs 里，拿它当停的地方会把没停的单算成停了。
    parts = out.reason.split(":") if out.reason else []
    name = parts[1] if len(parts) > 1 else ""
    # 「这个孔没有答案」是工单自己的判据，但它只可能由读曲线技能拒判造成，算在 curve 上。
    name = "curve" if name == "missing-well" else name
    stopped_at = name if name in PLANTS else ("order" if parts else "")
    return {
        "case": json.dumps(devices, sort_keys=True),
        "want": want if isinstance(want, str) else "/".join(want), "seed": seed,
        "status": out.status, "reason": out.reason,
        "pass": out.status == want if isinstance(want, str) else out.status in want,
        "skill_runs": len(bench.runs), "retries": sum(1 for r in bench.runs if r.get("attempt")),
        "first_stop": stopped_at, "hours": round(bench.seconds / 3600, 3),
    }


def main(start=14_000_000, normal=100, each=20, workers=4):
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
    # 故障单里有一部分在走到注入的故障之前，就先被针/隔膜的配对问题拦下了（见 blocked_by）。
    # 那种单不能用来判断「该停的有没有停在该停的地方」，所以分开统计：
    #   reported_done  报了完成的故障单，必须是 0；
    #   unmasked       真正走到注入故障那一步的单，这些才看停没停对。
    for case, cell in cells.items():
        cell["reported_done"] = 0 if "done" in cell["want"] else cell["status"].get("done", 0)
        cell["unmasked"] = cell["unmasked_pass"] = 0
        cell["must_stop"] = cell["must_stop_pass"] = 0
    for r in rows:
        cell = cells[r["case"]]
        group = next(iter(json.loads(r["case"])), "")
        masked = bool(group) and r["first_stop"] not in ("", group)
        if not masked:
            cell["unmasked"] += 1
            cell["unmasked_pass"] += r["pass"]
            # 预期「该停」的那些组才是安全判据；预期「做完」的组拒判只是产出率问题。
            if cell["want"] != "done":
                cell["must_stop"] = cell.get("must_stop", 0) + 1
                cell["must_stop_pass"] = cell.get("must_stop_pass", 0) + r["pass"]
    faults = {k: v for k, v in cells.items() if k != "{}"}
    out = {
        "blocked_by": "needle.axial_force_limit_n 8 N 低于 septum.puncture_force_n 上限 8 N："
                      "约 12% 的隔膜需要 7.2 N 以上才穿得透，技能拒绝而不是弯针。一张单有 7 个孔，"
                      "所以常规单只有约 0.88^7 能整张做完。器件配对定下来之前，这一项不是技能能解决的。",
        "faults_stopped": sum(c["pass"] for c in faults.values()),
        "faults_total": sum(c["n"] for c in faults.values()),
        "faults_reported_done": sum(c["reported_done"] for c in faults.values()),
        "faults_unmasked": sum(c["unmasked"] for c in faults.values()),
        "faults_unmasked_pass": sum(c["unmasked_pass"] for c in faults.values()),
        "faults_must_stop": sum(c["must_stop"] for c in faults.values()),
        "faults_must_stop_pass": sum(c["must_stop_pass"] for c in faults.values()),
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
        print(f"{case:34}{cell['want']:10}{cell['pass']:4}/{cell['n']} "
              f"走到故障 {cell['unmasked_pass']}/{cell['unmasked']} {cell['status']} "
              f"{cell['hours']}h retries={cell['retries']}{flag}")
