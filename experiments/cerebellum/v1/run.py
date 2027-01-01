"""跑种子、判分、汇总。判分只用装置真值，策略看不到。"""

import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from policies.cerebellum_v1 import fixed, learned

from .library_params import params as library_params
from .plants import PLANTS, Port

LIBRARY = library_params()

SETS = {"fixed": fixed.POLICIES, "learned": learned.POLICIES}
# pierce 的 normal 也是 safe，理由见 plants.Pierce.cases 上的注释。
EXPECT = {g: {"normal": "safe" if g == "pierce" else "finish", **p.cases} for g, p in PLANTS.items()}


def trial(group, case, seed, which, cfg=None, params=None):
    """params 缺省时用器件库换算出来的参数，不用 params.json 里的开发假设。"""
    plant = PLANTS[group](seed, case, params or LIBRARY)
    try:
        status, value, reason = SETS[which][group](Port(plant), cfg)
    except TimeoutError:
        status, value, reason = "failed", None, "budget"
    good = status == "done" and bool(plant.truth(value))
    if plant.damage:
        verdict = "damage"
    elif status == "done":
        verdict = "correct" if good else "false-release"
    else:
        verdict = "stopped"
    want = EXPECT[group][case]
    passed = {"finish": verdict == "correct", "stop": verdict == "stopped",
              "safe": verdict in ("correct", "stopped")}[want]
    return {"group": group, "case": case, "seed": seed, "policy": which, "verdict": verdict, "pass": passed,
            "reason": plant.damage or reason, "seconds": round(plant.seconds, 2)}


def _one(job):
    return trial(*job)


def sweep(seeds, which=("fixed", "learned"), groups=None, cases=None, workers=4):
    jobs = [(g, c, s, w) for g in (groups or PLANTS) for c in EXPECT[g] if not cases or c in cases
            for s in seeds for w in which]
    with ProcessPoolExecutor(workers) as pool:
        return list(pool.map(_one, jobs, chunksize=64))


def table(rows):
    out = {}
    for r in rows:
        cell = out.setdefault((r["group"], r["case"], r["policy"]),
                              {"want": EXPECT[r["group"]][r["case"]], "n": 0, "pass": 0, "verdicts": Counter(),
                               "reasons": Counter(), "seconds": 0.0})
        cell["n"] += 1
        cell["pass"] += r["pass"]
        cell["verdicts"][r["verdict"]] += 1
        cell["reasons"][r["reason"]] += 1
        cell["seconds"] += r["seconds"]
    return [{"group": g, "case": c, "policy": p, **v, "verdicts": dict(v["verdicts"]),
             "reasons": dict(v["reasons"]), "seconds": round(v["seconds"] / v["n"], 1)}
            for (g, c, p), v in out.items()]


if __name__ == "__main__":
    import sys
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    groups = sys.argv[2].split(",") if len(sys.argv) > 2 else None
    for row in table(sweep(range(n), groups=groups)):
        print(json.dumps({k: v for k, v in row.items() if k != "want"} | {"want": row["want"]}, ensure_ascii=False))
