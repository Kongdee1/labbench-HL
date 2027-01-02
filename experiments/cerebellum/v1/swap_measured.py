"""把库里的假设值换成实测值，并只重跑受影响的那部分。

台架测完之后要做的事就是这一件。它不替你改器件库——改库是器件库那条线的事——
而是：读出库里现在哪些键是假设值，拿一份实测值对照，算出哪些技能读了这些键，
然后只重跑那些技能，其余的冻结结果照旧有效。

    python -m experiments.cerebellum.v1.swap_measured --measured measured.json
    python -m experiments.cerebellum.v1.swap_measured --dry-run     # 只看范围，不跑

measured.json 的格式就是 analyze.py 输出的 library_values：
    {"septum.puncture_force_n": {"range": [3.1, 7.4], "source": "measured"}, ...}
"""

import argparse
import json
from pathlib import Path

from .library_params import READS, lib

HERE = Path(__file__).parent


def scope(measured):
    """哪些技能读了这些键，就只有哪些技能要重跑。"""
    keys = set(measured)
    hit = {g: sorted(set(ks) & keys) for g, ks in READS.items()}
    return {g: ks for g, ks in sorted(hit.items()) if ks}


def moved(measured):
    """实测值和库里现在的值差多少。没差就不必重跑。"""
    now = lib()
    out = {}
    for key, value in measured.items():
        old = now.get(key, {})
        before = old.get("value", old.get("range"))
        after = value.get("value", value.get("range"))
        out[key] = {"before": before, "after": after, "source_before": old.get("source", "missing"),
                    "changed": before != after}
    return out


def plan(measured):
    diff = moved(measured)
    changed = {k: v for k, v in diff.items() if v["changed"]}
    groups = scope(changed)
    orders = bool(groups)  # 任何技能重跑，整单都要整批重跑：技能是串起来用的
    return {
        "keys": diff,
        "changed": sorted(changed),
        "skills_to_retrain": sorted(groups),
        "reads": groups,
        "orders_to_rerun": orders,
        "unaffected_skills": sorted(set(READS) - set(groups)),
        "note": "重跑范围按「谁读了这个键」算，依据是冻结记录里的 rests_on，不是靠回忆。"
                "任何一个技能重跑，整单都要整批重跑，因为技能是串起来用的。",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--measured", help="实测值 JSON，格式同 analyze.py 的 library_values")
    ap.add_argument("--dry-run", action="store_true", help="只打印范围，不跑")
    args = ap.parse_args()
    if not args.measured:
        # 没给实测值就按「台架会动哪些键」预演一遍，方便现在就看清范围。
        demo = {"septum.puncture_force_n": {"range": [3.1, 7.4], "source": "measured"},
                "septum.withdraw_drag_n": {"range": [0.4, 1.9], "source": "measured"}}
        out = plan(demo)
        out["note"] += " 这是按台架预计会动的两个键预演的，不是实测结果。"
    else:
        out = plan(json.loads(Path(args.measured).read_text()))
    print(json.dumps(out, indent=2, ensure_ascii=False))
    if args.dry_run or not args.measured:
        return
    print("\n下一步（手动执行，确认范围无误之后）：")
    print("  1. 请器件库那条线把实测值写进 library/parts/lab-v1-sim.json（source: measured）")
    print("  2. python -m experiments.cerebellum.v1.freeze")
    for g in out["skills_to_retrain"]:
        print(f"  3. python -m experiments.cerebellum.v1.validate <新种子>   # 只看 {g}")
    print("  4. python -m experiments.cerebellum.v1.e2e <新种子>           # 整单整批重跑")


if __name__ == "__main__":
    main()
