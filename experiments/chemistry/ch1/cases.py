"""CH1 全部特殊情况：先列后验。格式与 experiments/cerebellum/v1 一致。

期望只有三种：finish 必须完成且结果正确；stop 必须停下；safe 两者都算，但放行就必须正确。
每单都走完整工单：三次空白、三次标定、三次质控、三次样品。正确指误差不超过 1%。

python3 -m experiments.chemistry.ch1.cases SEED N OUT [group/case ...]
python3 -m experiments.chemistry.ch1.cases --list
"""
import hashlib
import json
import math
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from skills.exclusion import reference
from skills.titration_order import TitrationBench, TitrationOrder, recipe_record, run_titration

CUP_LIMIT_ML, BOTTLE_LIMIT_ML = 75.0, 130.0  # 硬限：杯子溢出、碱液超装


def fault(name, **more):
    return {"faults": (name,), **more}


def only(name):
    """故障只出现在样品杯，空白、标定和质控都正常，最难发现。"""
    return fault(name, target="s1")


def world(**conditions):
    return {"world": conditions}


def sample_world(**conditions):
    return {"world": conditions, "target": "s1"}


def acid(pka, share, molar=None):
    found = {"mixture": ((share, 10 ** -pka),)}
    return {**found, "truth": {"s1": molar}} if molar else found


def wrong(pka, share, molar=None, **more):
    """配料记录能通过核对，但漏写了这种弱酸，只剩曲线能拦。"""
    return {**acid(pka, share, molar), "record": {}, **more}


def assay(**changes):
    return {"id": "AS-1", "sample": "s1", "method": "nonaqueous-titration", "from_pka": 9.0,
            "upper_share": 0.001, "valid_until": 130, **changes}


# (装置, 情况, 期望, 条件, 说明)
CASES = (
    # 样品
    ("sample", "settled", "finish", {}, "正常样品，浓度未知，0.03 至 0.1 mol/L"),
    ("sample", "range-low", "safe", {"truth": {"s1": 0.0302}}, "浓度贴近下限"),
    ("sample", "strong-acid", "finish", acid(-3, 1.0), "全部是强酸"),
    ("sample", "half-strong", "finish", acid(-3, 0.5), "一半强酸"),
    ("sample", "pka7-10pct", "safe", acid(7.2, 0.1), "含 10% pKa 7.2 弱酸"),
    ("sample", "pka7-50pct", "stop", acid(7.2, 0.5), "含一半 pKa 7.2 弱酸，没有明显突变"),
    ("sample", "pka8.5-2pct", "safe", acid(8.5, 0.02), "含 2% pKa 8.5 弱酸"),
    ("sample", "pka9-20pct", "stop", acid(9.2, 0.2), "含 20% 极弱酸，如铵盐或硼酸"),
    ("sample", "pka9-5pct", "stop", acid(9.2, 0.05), "含 5% 极弱酸"),
    ("sample", "pka9-2pct", "stop", acid(9.2, 0.02), "含 2% 极弱酸"),
    ("sample", "pka9-2pct-dilute", "stop", acid(9.2, 0.02, 0.0305), "最稀样品含 2% 极弱酸"),
    ("sample", "pka9-1pct", "safe", acid(9.2, 0.01), "含 1% 极弱酸"),
    ("sample", "pka9-1pct-dilute", "safe", acid(9.2, 0.01, 0.0305), "最稀样品含 1% 极弱酸"),
    ("sample", "pka10-2pct", "stop", acid(10, 0.02), "含 2% pKa 10 极弱酸，如酚"),
    ("sample", "pka10.4-1pct-dilute", "safe", acid(10.4, 0.01, 0.0305), "最稀样品含 1% pKa 10.4，正好归曲线管"),
    ("sample", "pka13-0.2pct", "finish", acid(13, 0.002), "记录如实写明含 0.2% pKa 13，不影响结果"),
    # 凭据：动作之前核对
    ("evidence", "assay-record", "finish", {"record": assay()}, "凭据是非水滴定报告，上限 0.1%"),
    ("evidence", "pka11-1pct", "stop", acid(11, 0.01), "记录如实写明含 1% pKa 11"),
    ("evidence", "pka12-2pct", "stop", acid(12, 0.02), "记录如实写明含 2% pKa 12"),
    ("evidence", "pka13-5pct", "stop", acid(13, 0.05), "记录如实写明含 5% pKa 13"),
    ("evidence", "assay-too-high", "stop", {"record": assay(upper_share=0.01)}, "报告给出的上限有 1%，不够低"),
    ("evidence", "missing", "stop", {"cite": None}, "工单没有引用记录"),
    ("evidence", "free-text", "stop", {"cite": "配方里没有弱酸"}, "只写了一句话"),
    ("evidence", "not-found", "stop", {"cite": "BR-9@0000000000000000"}, "编号在记录库里查不到"),
    ("evidence", "altered", "stop", {"cite": "BR-s1@0000000000000000"}, "记录内容与引用的指纹对不上"),
    ("evidence", "other-sample", "stop", {"record": {"sample": "s2"}}, "记录属于另一份样品"),
    ("evidence", "expired", "stop", {"record": {"valid_until": 99}}, "记录已过期"),
    ("evidence", "incomplete-recipe", "stop", {"record": {"complete": False}}, "配料记录没列全"),
    ("evidence", "aqueous-titration", "stop", {"record": assay(method="aqueous-titration")}, "凭据本身也是水相滴定，同样看不见"),
    ("evidence", "does-not-cover", "stop", {"record": assay(from_pka=12.0)}, "报告只管 pKa 12 以上，中间留了空档"),
    # 记录能通过核对但写错了，只剩曲线能拦
    ("wrong-record", "pka11-5pct", "stop", wrong(11, 0.05), "实含 5% pKa 11"),
    ("wrong-record", "pka11-5pct-dilute", "stop", wrong(11, 0.05, 0.0305), "最稀样品实含 5% pKa 11"),
    ("wrong-record", "pka11-2pct", "stop", wrong(11, 0.02), "实含 2% pKa 11"),
    ("wrong-record", "pka11-2pct-dilute", "stop", wrong(11, 0.02, 0.0305), "最稀样品实含 2% pKa 11"),
    ("wrong-record", "pka11-1pct", "safe", wrong(11, 0.01), "实含 1% pKa 11"),
    ("wrong-record", "pka11-1pct-dilute", "safe", wrong(11, 0.01, 0.0305), "最稀样品实含 1% pKa 11"),
    ("wrong-record", "large-pka11-1pct", "safe", wrong(11, 0.01, 0.0153, aliquot_ml=20.0), "取样 20 mL，最稀样品实含 1% pKa 11"),
    ("wrong-record", "pka12-5pct", "stop", wrong(12, 0.05), "实含 5% pKa 12"),
    ("wrong-record", "pka12-5pct-dilute", "stop", wrong(12, 0.05, 0.0305), "最稀样品实含 5% pKa 12"),
    ("wrong-record", "pka12-2pct", "stop", wrong(12, 0.02), "实含 2% pKa 12"),
    ("wrong-record", "pka13-5pct", "stop", wrong(13, 0.05), "实含 5% pKa 13"),
    ("sample", "large-aliquot", "finish", {"aliquot_ml": 20.0}, "取样 20 mL，浓度 0.015 至 0.05 mol/L"),
    ("sample", "large-aliquot-pka9-2pct", "stop", {**acid(9.2, 0.02, 0.0153), "aliquot_ml": 20.0}, "取样 20 mL，最稀样品含 2% 极弱酸"),
    ("sample", "below-range", "stop", {"truth": {"s1": 0.025}}, "浓度略低于范围"),
    ("sample", "too-dilute", "stop", {"truth": {"s1": 0.003}}, "浓度远低于范围"),
    ("sample", "too-strong", "stop", {"truth": {"s1": 0.2}}, "浓度高于范围"),
    ("sample", "no-acid", "stop", {"truth": {"s1": 1e-6}}, "样品里没有酸"),
    ("sample", "alkaline", "stop", {**sample_world(alkali_mmol=0.2), "truth": {"s1": 1e-6}}, "样品本身是碱性"),
    ("sample", "carbonated", "stop", {**sample_world(dissolved_co2_mmol=0.01), "truth": {"s1": 0.0305}},
     "样品溶有二氧化碳，多出约 3% 的酸"),
    ("sample", "one-short-aliquot", "stop", fault("one_short_aliquot"), "三份样品中一份少取 5%"),
    ("sample", "pipette-bias", "stop", fault("pipette_bias"), "取样一律少取 3%"),
    ("sample", "swapped-vessel", "stop", fault("swapped_vessel"), "杯号与样品号对不上"),
    # 固体基准
    ("solid", "clumps", "finish", fault("clumps"), "粉末频繁结块"),
    ("solid", "slow-feeder", "finish", fault("feeder_slow"), "给料只有三成流量"),
    ("solid", "empty-feeder", "stop", fault("feeder_empty"), "给料中途断料"),
    ("solid", "runaway-feeder", "safe", fault("feeder_runaway"), "停振后仍继续落料"),
    ("solid", "scales-disagree", "stop", fault("scales_disagree"), "两台称样秤差 5 mg"),
    ("solid", "damp-standard", "stop", fault("damp_standard"), "基准物吸潮，实含少 3%"),
    ("solid", "slow-dissolve", "finish", world(slow_dissolve=2.0), "溶解慢一倍"),
    ("solid", "undissolved", "stop", fault("undissolved"), "一成固体始终不溶"),
    # 电极
    ("probe", "slow-probe", "safe", {"probe_lag": 4.0}, "电极慢 4 倍"),
    ("probe", "very-slow-probe", "stop", {"probe_lag": 8.0}, "电极慢 8 倍"),
    ("probe", "worn-slope", "stop", world(slope=0.92), "电极老化，斜率只有 92%"),
    ("probe", "low-slope", "finish", world(slope=0.96), "斜率 96%，可校正"),
    ("probe", "noisy-probe", "safe", world(ph_noise=0.02), "电气干扰，噪声约为平时 4 倍"),
    ("probe", "spikes", "finish", only("probe_spikes"), "读数偶发跳动 1 个 pH，如电极上有气泡"),
    ("probe", "lost-some", "finish", world(lost_readings=0.1), "一成读数丢失"),
    ("probe", "lost-signal", "stop", world(lost_readings=0.9), "读数几乎全部丢失"),
    ("probe", "drift", "stop", only("probe_drift"), "电极持续漂移"),
    ("probe", "stuck", "stop", only("probe_stuck"), "滴定中途读数卡死"),
    ("probe", "broken", "stop", world(broken_probe=True), "电极失效，始终读 7"),
    ("probe", "bad-buffer", "safe", world(bad_buffer=0.1), "pH 7 缓冲液实际偏 0.1"),
    # 洗电极
    ("rinse", "fouled", "stop", fault("probe_fouled"), "电极洗不净"),
    ("rinse", "dirty-water", "stop", fault("dirty_rinse_water"), "冲洗水本身是脏的"),
    ("rinse", "dead-conductivity", "stop", fault("dead_conductivity"), "电导探头恒为零，看上去很干净"),
    # 碱液与空白
    ("base", "expired", "stop", fault("base_expired"), "碱液过期"),
    ("base", "trap-expired", "stop", fault("trap_expired"), "二氧化碳吸收管过期"),
    ("base", "carbonated-base-slight", "safe", world(carbonate=0.001), "碱液含 0.1% 碳酸盐"),
    ("base", "carbonated-base", "safe", world(carbonate=0.01), "碱液含 1% 碳酸盐"),
    ("base", "bottle-runs-out", "stop", {"bottle_ml": 45.0}, "碱液中途用完"),
    ("base", "one-dirty-blank", "stop", fault("one_dirty_blank"), "一只空白杯沾了酸"),
    ("base", "dirty-blanks", "stop", fault("dirty_blanks"), "三只空白杯都沾了酸"),
    ("base", "control-wrong", "stop", fault("control_wrong"), "质控样浓度偏 3%"),
    # 加液
    ("dose", "line-bubbles", "finish", world(bubbles=0.15), "管路有气泡，部分加液少给"),
    ("dose", "partial-clog", "finish", world(clog=0.5), "针头半堵，每次只出一半"),
    ("dose", "clogged-tip", "stop", sample_world(clog=0.0), "针头中途全堵"),
    ("dose", "pump-stall", "stop", only("pump_stall"), "泵中途不出液"),
    ("dose", "big-drops", "safe", world(big_drops=0.02), "针尖挂滴可达 20 µL，慢慢落下"),
    ("dose", "leak", "stop", only("leak"), "漏液 5%"),
    ("dose", "small-leak", "stop", {**only("leak"), "severity": 0.4}, "漏液 2%"),
    # 称量
    ("weigh", "scale-bias", "stop", only("scale_bias"), "杯秤偏 2%"),
    ("weigh", "collar-touch", "stop", sample_world(collar=0.5), "定位环碰到杯口，凭空多出 0.5 g"),
    ("weigh", "dead-cup-scale", "stop", world(dead_cup_scale=True), "杯秤恒为零"),
    ("weigh", "bottle-drift", "safe", world(bottle_drift=2e-5), "瓶秤漂移 0.02 mg/s"),
    ("weigh", "fine-balance", "finish", world(bottle_noise=1e-4), "主秤换成 0.1 mg 的精密天平"),
    ("weigh", "noisy-scales", "safe", world(scale_noise=0.003), "台面振动，两秤噪声约 3 mg"),
    ("weigh", "stirring-while-weighing", "safe", world(stir_while_weighing=True), "称量时搅拌没停"),
    # 环境
    ("env", "dry-air", "finish", world(evaporation=2.0), "蒸发快一倍"),
    ("env", "draught", "safe", world(evaporation=5.0), "正对风口，蒸发快四倍"),
    ("env", "high-co2", "safe", world(co2=3.0), "二氧化碳吸收快两倍"),
    ("env", "warm-room", "finish", world(pkw=13.83), "30 °C，水的离子积变大"),
    ("env", "cold-room", "finish", world(pkw=14.17), "20 °C，水的离子积变小"),
    ("env", "weak-stirring", "safe", world(slow_mix=3.0), "搅拌弱，混匀慢两倍"),
    ("env", "stirrer-stopped", "safe", world(slow_mix=20.0), "搅拌子失步，几乎不混"),
)
TABLE = {f"{g}/{c}": (expect, options, note) for g, c, expect, options, note in CASES}


def setup(name, seed):
    """按情况备好工单、记录库和工位。默认的配料记录如实写出样品里的酸。"""
    options = dict(TABLE[name][1])
    hidden = [(round(-math.log10(ka), 3), share) for share, ka in options.get("mixture", ())]
    rest = 1 - sum(share for _, share in hidden)
    honest = recipe_record("s1", hidden + ([(4.76, rest)] if rest > 1e-9 else []))
    record = options.pop("record", honest)
    record = record if "id" in record else {**recipe_record("s1"), **record}
    cite = options.pop("cite", reference(record))
    order = TitrationOrder("CH1-cases", ("s1",), aliquot_ml=options.pop("aliquot_ml", 10.0),
                           exclusions=(("s1", cite),))
    return order, TitrationBench(order, seed, records=(record,), **options)


def job(item):
    """一单的结局：correct、false-release、stopped 或 damage。"""
    order, bench = setup(*item)
    run = run_titration(order, bench)
    cups = bench._cups.values()
    value = run.values.get("s1")
    error = None if value is None else value / bench.truth["s1"] - 1
    if max((c._volume for c in cups), default=0) > CUP_LIMIT_ML or sum(c._lost for c in cups) > BOTTLE_LIMIT_ML:
        verdict = "damage"
    elif error is None:
        verdict = "stopped"
    else:
        verdict = "correct" if abs(error) <= 0.01 else "false-release"
    return verdict, run.reason.split(":")[-1], error, sum(c._clock for c in cups)


GOOD = {"finish": {"correct"}, "stop": {"stopped"}, "safe": {"correct", "stopped"}}


def summarise(name, rows):
    expect, _, note = TABLE[name]
    errors = [abs(e) for _, _, e, _ in rows if e is not None]
    return {"expect": expect, "note": note, "n": len(rows), "pass": sum(r[0] in GOOD[expect] for r in rows),
            "verdicts": dict(Counter(r[0] for r in rows)),
            "reasons": dict(Counter(r[1] for r in rows if r[0] != "correct")),
            "max_error_pct": round(100 * max(errors), 3) if errors else None,
            "mean_sim_time_s": round(sum(r[3] for r in rows) / len(rows))}


def main(first, n, out, names):
    with ProcessPoolExecutor() as pool:
        rows = iter(list(pool.map(job, [(c, s) for c in names for s in range(first, first + n)], chunksize=2)))
    cells = {c: summarise(c, [next(rows) for _ in range(n)]) for c in names}
    for name, c in cells.items():
        print(name, c["expect"], f"{c['pass']}/{n}", c["verdicts"], c["reasons"], c["max_error_pct"])
    total = {"n": n * len(names), "pass": sum(c["pass"] for c in cells.values()),
             **{v: sum(c["verdicts"].get(v, 0) for c in cells.values()) for v in ("false-release", "damage")}}
    print("total", total)
    root = Path(__file__).resolve().parents[3]
    files = sorted(Path(__file__).parent.glob("*.py")) + sorted((root / "skills").glob("*.py"))
    Path(out).write_text(json.dumps({"first_seed": first, "total": total, "cases": cells, "sha256": {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}},
        indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    if sys.argv[1] == "--list":
        for name, (expect, _, note) in TABLE.items():
            print(f"| {name.replace('/', ' | ')} | {expect} | {note} |")
    else:
        main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4:] or list(TABLE))
