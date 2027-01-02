"""技能复用验证：同一张 qPCR 工单，四种组合各跑一遍，数有几个技能是原样复用的。

四种组合 = 两种机构（龙门、机械臂）× 两种密封（穿刺、开盖）。问题是具体的：
同一份冻结策略，换一种机构、换一种密封，还能不能用，能用的是哪几个。

「原样复用」的判法分两层，两层都要过：
  1. 代码一层：策略函数是同一个对象，契约没有改。这一层是必要条件，但不够——
     代码一样不等于换了参数还成立。
  2. 能力一层：把这一种组合的器件参数喂给同一份冻结策略，它还达不达得到预登记的门槛。

只过第一层不算复用，那只是「代码没动」。
"""

import json
from collections import Counter
from pathlib import Path

from skills.contract import Failed, Uncertain

from policies.cerebellum_v1 import learned

from .library_params import params
from .order import LiveBench, run as run_pierce
from .plants import PLANTS, Port
from .run import trial

HERE = Path(__file__).parent

# 机构：对中链的第一项不同。龙门是重复定位 0.5 mm（库里 aim.gantry_mm）。
# 机械臂的跨台绝对定位误差库里没有——UR12e 的 0.05 mm 是重复性，不是跨台绝对值，
# arm 分支的 library/assemblies/arm-v1.md 已经写明这一点。所以这里不替它假设一个数，
# 而是扫一条梯度，算出「跨台定位误差到多大，穿刺就不能原样复用了」。
MACHINES = {
    "gantry": {"note": "龙门重复定位 0.5 mm，库里 aim.gantry_mm，derived", "place_mm": 0.5},
    # 机械臂这一行故意和龙门取同一个数：跨台绝对定位误差库里没有，我不替它假设一个。
    # 所以「机构」这一轴在四格表里本身不带信息，真正的结论在下面那条梯度里。
    "arm": {"note": "机械臂跨台绝对定位误差，库里没有这一项，不假设；"
                    "这一行与龙门取同值，只用来核对换机构时技能有没有动", "place_mm": 0.5},
}

# 密封：穿刺走 pierce，开盖走 fetch -> lid -> ... -> press。
SEALS = ("pierce", "capopen")


def aim_budget(place_mm, table=None):
    """按机构的定位误差重算对中预算，返回 (合计, 公差, 各项)。"""
    t = table or params()
    chain = {
        "机构定位": place_mm,
        "落座残差": t["seat"]["accept_mm"][1],
        "管在孔里": t["pierce"]["aim_mm"][1] - place_mm - t["seat"]["accept_mm"][1]
                    - 0.05 - 0.2,  # 其余项由库里的链反推，保持与器件库一致
        "定位销": 0.05,
        "隔膜中心": 0.2,
    }
    return sum(chain.values()), t["pierce"]["aim_tolerance_mm"][1], chain


class CapOpenBench(LiveBench):
    """开盖路线：取管、撬盖、加样、压盖。穿刺那一步换成这四步。"""

    def vol11(self, port, source, well, amount_ul):
        # 取管放回和撬盖压盖都按这一支管固定抽样：同一支管重试还是同一支。
        self.skill("fetch", key=f"tube:{well}")
        self.skill("lid", key=f"lid:{well}")
        self.skill("level", key=f"liquid:{source}")
        out = super(LiveBench, self).vol11(port, source, well, amount_ul)
        self.skill("press", key=f"lid:{well}")
        return out


def one(machine, seal, seed, devices=None):
    """跑一张单，返回 (结论, 用到的技能, 停在哪里)。"""
    bench_cls = CapOpenBench if seal == "capopen" else LiveBench
    table = params()
    # 机构只改对中链的第一项，其余参数不动：这样四种组合之间唯一的差别是机构和密封。
    shift = MACHINES[machine]["place_mm"] - MACHINES["gantry"]["place_mm"]
    if shift:
        lo, hi = table["pierce"]["aim_mm"]
        table["pierce"]["aim_mm"] = [lo, hi + shift]
    from skills.order import Order
    from skills.orchestrator import run_order
    order = Order(order=f"QP1-{machine}-{seal}", target="gene-x", samples=("s1", "s2", "s3"))
    bench = bench_cls(order, (), devices or {}, seed, table)
    out = run_order(order, bench)
    used = sorted({r["group"] for r in bench.runs})
    stops = [f'{r["group"]}:{r["reason"]}' for r in bench.runs if r["status"] != "done"]
    return out.summary(), used, stops


def reuse_table(n=40, start=70_000_000):
    """四种组合各跑 n 张单，统计每个技能在每种组合里用到没有、合格率多少。"""
    rows = {}
    for machine in MACHINES:
        for seal in SEALS:
            key = f"{machine}/{seal}"
            done = Counter()
            used = Counter()
            for i in range(n):
                summary, groups, _ = one(machine, seal, start + i)
                done[summary["status"]] += 1
                for g in groups:
                    used[g] += 1
            rows[key] = {"orders": dict(done), "skills": dict(used)}
    return rows


def arm_sweep(rungs=(0.5, 0.7, 0.9, 1.1, 1.3, 1.6, 2.0), n=200, start=71_000_000):
    """跨台定位误差的梯度：穿刺到哪一档就不能原样复用了。

    判据是预登记的那一条：常规情况下合格率不低于 95%，且误放行为 0。
    """
    out = []
    for place in rungs:
        table = params()
        lo, hi = table["pierce"]["aim_mm"]
        table["pierce"]["aim_mm"] = [lo, hi + place - MACHINES["gantry"]["place_mm"]]
        total, tol, _ = aim_budget(place, table)
        cnt = Counter()
        for s in range(start, start + n):
            plant = PLANTS["pierce"](s, "normal", table)
            status, value, reason = learned.POLICIES["pierce"](Port(plant))
            ok = status == "done" and plant.truth(value)
            cnt["pass" if ok else ("false-release" if status == "done" else "refused")] += 1
            if plant.damage:
                cnt["damage"] += 1
        out.append({"place_mm": place, "budget_mm": round(total, 3), "tolerance_mm": tol,
                    "fits": total <= tol, **cnt})
    return out


def headroom(table=None):
    """对中预算还剩多少余量，以及跨台定位误差最大能到多少。

    这是给器件库选机械臂用的那个数：链上其余项不变时，机构这一项的上限。
    """
    t = table or params()
    total, tol, chain = aim_budget(MACHINES["gantry"]["place_mm"], t)
    return {"budget_mm": round(total, 3), "tolerance_mm": tol,
            "headroom_mm": round(tol - total, 3),
            "machine_limit_mm": round(MACHINES["gantry"]["place_mm"] + tol - total, 3),
            "chain": {k: round(v, 3) for k, v in chain.items()}}


def main(n=40):
    report = {"reuse": reuse_table(n), "arm_sweep": arm_sweep(), "headroom": headroom(),
              "note": "同一份冻结策略，四种组合各跑一遍；机构只改对中链的第一项。"
                      "机械臂的跨台定位误差库里没有，所以四格表的机构轴不带信息，"
                      "结论在 arm_sweep 和 headroom 里。"}
    (HERE / "variants.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for key, row in report["reuse"].items():
        print(f'{key:16}', row["orders"], "| skills:", len(row["skills"]), sorted(row["skills"]))
    print()
    h = report["headroom"]
    print(f'对中预算 {h["budget_mm"]}/{h["tolerance_mm"]}，余量 {h["headroom_mm"]} mm；'
          f'机构定位误差上限 {h["machine_limit_mm"]} mm')
    for r in report["arm_sweep"]:
        print(f'跨台 {r["place_mm"]:.1f} mm  预算 {r["budget_mm"]:.2f}/{r["tolerance_mm"]}'
              f'  {"在公差内" if r["fits"] else "超出公差"}  '
              f'合格 {r.get("pass", 0)}  拒判 {r.get("refused", 0)}  误放行 {r.get("false-release", 0)}')


if __name__ == "__main__":
    main()
