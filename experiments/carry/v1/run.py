"""跑种子、判分、汇总。判分只用装置真值，策略看不到。"""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from policies.carry_v1 import fixed, learned

from .plant import Carry, Port

EXPECT = {"normal": "finish", **Carry.cases}
# 已知盲区：不设期望，单独报告放行率。两处故障正好抵消时，称量本身看不出来。
BLIND = ("masked-leak", "biased-leak")
SETS = {"fixed": fixed.carry, "learned": learned.carry}


def trial(case, seed, which="learned", cfg=None, params=None, size=None, policy=None):
    plant = Carry(seed, case, params, size)
    try:
        status, value, reason = (policy or SETS[which])(Port(plant), cfg)
    except TimeoutError:
        status, value, reason = "failed", None, "budget"
    if plant.damage:
        verdict = "damage"
    elif status == "done":
        verdict = "correct" if plant.truth(value) else "false-release"
    else:
        verdict = "stopped"
    want = EXPECT.get(case)
    passed = {"finish": verdict == "correct", "stop": verdict == "stopped",
              "safe": verdict in ("correct", "stopped"), None: None}[want]
    return {"case": case, "seed": seed, "policy": which, "verdict": verdict, "pass": passed, "want": want,
            "reason": plant.damage or reason, "seconds": round(plant.seconds, 1), "net": plant.nominal}


def _one(job):
    return trial(*job)


def sweep(seeds, cases=None, which=("fixed", "learned"), workers=4):
    jobs = [(c, s, w) for c in (cases or EXPECT) for w in which for s in seeds]
    with ProcessPoolExecutor(workers) as pool:
        return list(pool.map(_one, jobs, chunksize=16))


def table(rows):
    out = {}
    for r in rows:
        cell = out.setdefault((r["case"], r["policy"]), {"case": r["case"], "policy": r["policy"], "want": r["want"],
                              "n": 0, "pass": 0, "verdicts": Counter(), "reasons": Counter(), "seconds": 0.0})
        cell["n"] += 1
        cell["pass"] += bool(r["pass"])
        cell["verdicts"][r["verdict"]] += 1
        cell["reasons"][r["reason"]] += 1
        cell["seconds"] += r["seconds"]
    for cell in out.values():
        cell["seconds"] = round(cell["seconds"] / cell["n"], 1)
        cell["verdicts"], cell["reasons"] = dict(cell["verdicts"]), dict(cell["reasons"])
    return list(out.values())


if __name__ == "__main__":
    import sys
    start, n = (int(a) for a in sys.argv[1:3])
    for c in table(sweep(range(start, start + n), (sys.argv[3].split(",") if len(sys.argv) > 3 else None))):
        print(f"{c['policy']:8}{c['case']:16}{c['want']!s:7}{c['pass']:4}/{c['n']}", c["verdicts"], c["reasons"], c["seconds"])
