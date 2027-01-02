"""铺到更多工单：孔数变了，完成率怎么变，以及那条复利关系对不对得上。

我先前把常规单完成率报成一个数（82、86、87、91、93），那是误导的。一张单要穿过
若干张膜、压回若干个盖子，每一件耗材都有自己的概率出事，所以整单完成率是每孔拒判率
按孔数复利的结果。这个脚本把这件事量出来：同一份冻结策略，样本数从 1 到 8，两条密封
路线各跑一遍，看实测的整单完成率和 (1-p)^n 对不对得上。

对得上，说明完成率可以由每孔拒判率和孔数算出来，不必每换一种单就重跑一次；
对不上，说明孔与孔之间有耦合，那比完成率本身更值得查。
"""

import json
from collections import Counter
from pathlib import Path

from skills.order import Order
from skills.orchestrator import run_order

from .order import LiveBench
from .variants import CapOpenBench
from .library_params import params

HERE = Path(__file__).parent

SAMPLES = {1: ("s1",), 3: ("s1", "s2", "s3"), 8: tuple(f"s{i}" for i in range(1, 9))}


def run_one(seal, samples, seed, table):
    cls = CapOpenBench if seal == "capopen" else LiveBench
    order = Order(order=f"QP1-{seal}-{len(samples)}", target="gene-x", samples=samples)
    bench = cls(order, (), {}, seed, table)
    out = run_order(order, bench)
    stops = [r for r in bench.runs if r["status"] != "done"]
    # 复利要按耗材数，不是按调用次数：同一个孔重试几次还是同一张膜，
    # 按调用次数算会把一件耗材的一次出事数成几次。
    wells = len({r.get("well") or r.get("case") for r in bench.runs if r["group"] == "curve"})
    # 这张单要是没做完，是栽在某一个孔的耗材上，还是栽在整单级的事情上（读不出阴性、
    # 装置级停机）？两者的区别决定了它随不随孔数复利，所以在这里就分开。
    per_well_groups = {"pierce", "lid", "press", "fetch"}
    blame = "none"
    if out.summary()["status"] != "done":
        blame = "well" if any(r["group"] in per_well_groups for r in stops) else "order"
    return out.summary()["status"], len(bench.runs), stops, max(wells, 1), blame


def sweep(n=60, start=73_000_000):
    table = params()
    rows = []
    for seal in ("pierce", "capopen"):
        for count, samples in SAMPLES.items():
            done = Counter()
            blames = Counter()
            calls = wells = 0
            for i in range(n):
                status, used, stops, w, blame = run_one(seal, samples, start + i, table)
                done[status] += 1
                blames[blame] += 1
                calls += used
                wells += w
            per_order_wells = wells / n
            # 每孔拒判率由「栽在孔上的单数」反解：1-(1-p)^孔数 = 栽在孔上的比例。
            share = blames["well"] / n
            per_well = 1.0 - (1.0 - share) ** (1.0 / per_order_wells) if share < 1 else 1.0
            order_level = blames["order"] / n
            per_order = done["done"] / n
            expect = (1.0 - per_well) ** per_order_wells * (1.0 - order_level)
            rows.append({"seal": seal, "samples": count, "orders": n,
                         "calls_per_order": round(calls / n, 1),
                         "wells_per_order": round(wells / n, 1),
                         "per_well_refusal": round(per_well, 5),
                         "per_order_refusal": round(order_level, 4),
                         "completed": done["done"], "completion": round(per_order, 3),
                         "compound_model": round(expect, 3),
                         "blame": dict(blames), "status": dict(done)})
    return rows


def main(n=60):
    rows = sweep(n)
    (HERE / "scale.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")
    print(f'{"密封":9}{"样本":>4}{"孔/单":>7}{"每孔拒判":>9}{"整单拒判":>9}'
          f'{"实测完成率":>10}{"两项模型":>9}')
    for r in rows:
        print(f'{r["seal"]:11}{r["samples"]:>3}{r["wells_per_order"]:>8}'
              f'{r["per_well_refusal"]:>10.4f}{r["per_order_refusal"]:>9.3f}'
              f'{r["completion"]:>10.2f}{r["compound_model"]:>9.2f}   {r["status"]}')


if __name__ == "__main__":
    main()
