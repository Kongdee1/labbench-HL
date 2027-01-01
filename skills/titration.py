"""CH1 滴定用的技能。契约、四种结果和能力通道与 QP1 共用，不改动它们。

97 项能力表里没有滴定动作，这里另立 CHEM 编号，通过 Channel 的表传入，
不冒充已冻结的能力编号。加液策略本身在 experiments/chemistry/ch1/。
"""

import hashlib
from pathlib import Path

from experiments.chemistry.ch1.adaptive import END_PH, HeuristicV2, steepest, titrate
from experiments.chemistry.ch1.baseline import Stop, dissolve
from experiments.chemistry.ch1.careful import MIX_S
from experiments.chemistry.ch1.handling import feed_powder, rinse_probe
from experiments.chemistry.ch1.lab import EVAPORATION_MAX, LEAK_LIMIT, RESIDUAL_LIMIT, Bench, mass_balance, probe_check
from experiments.chemistry.ch1.tail import blank_curve, crossing, extend
from experiments.chemistry.ch1.unknown import Seek, excess_ratio, resolved_endpoint
from policies.capabilities_v1.core import ok, require

from .channel import ROOT, Channel
from .contract import Failed, Param, Skill, Uncertain

# 证据矛盾是 uncertain；动作按自己的规则停下是 failed。
CONTRADICTIONS = {
    "mass_mismatch", "curve_too_short", "endpoint_too_coarse", "endpoint_not_bracketed",
    "curve_contradicts_model", "tail_too_short", "tail_not_reached", "readings_missing", "balance_undetermined", "probe_step_failed",
}
POLICIES = ("adaptive", "baseline", "careful", "handling", "lab", "tail", "unknown")
RANGE_LIMIT, CONTROL_LIMIT, WEIGH_LIMIT_MG, PROBE_LIMIT = 0.01, 0.01, 1.5, 0.2
RINSE_CLEAN = 4e-4  # 相对缓冲液本身的电导
EXCESS_LIMIT = 2.0  # 开发起点上正常样品最高 1.62，含 20% 极弱酸最低 2.6
BLANK_MAX_G = 0.08
UNKNOWN_MAX_G = 11.5  # 0.105 mol/L 的 10 mL 样品遇最稀碱液约需 11.1 g，另留尾段


# ---- 能力编号 ----

def chem01(response_s, slowest_s, slope, offset_ph):
    """电极响应够快，斜率正常。"""
    require(response_s <= slowest_s, "probe-too-slow")
    require(0.95 <= slope <= 1.03, "probe-slope")
    require(abs(offset_ph) <= 0.3, "probe-offset")
    return ok(response_s, slope=slope)


def chem02(turbidity, limit):
    """连续读数都澄清。"""
    require(len(turbidity) >= 3 and max(turbidity) < limit, "not-clear")
    return ok(max(turbidity), readings=len(turbidity))


def chem03(points, endpoint_g):
    """终点落在曲线内，且曲线越过突变段。"""
    masses = [m for m, _ in points]
    require(masses[0] < endpoint_g < masses[-1], "endpoint-outside-curve")
    require(points[-1][1] >= 9.8, "curve-not-finished")
    return ok(endpoint_g, points=len(points), last_ph=points[-1][1])


def chem11(first_mg, second_mg, target_mg, tolerance_mg):
    """独立判分：两台天平一致，且称量在目标范围内。"""
    require(abs(first_mg - second_mg) <= WEIGH_LIMIT_MG, "scales-disagree")
    mean = (first_mg + second_mg) / 2
    require(abs(mean - target_mg) <= tolerance_mg, "off-target")
    return ok(mean, difference_mg=first_mg - second_mg)


def chem12(reading, reference):
    """独立判分：工单结束后电极仍能读对缓冲液。"""
    require(abs(reading - reference) <= PROBE_LIMIT, "probe-drifted")
    return ok(reading - reference, reference=reference)


def chem13(expected, observed):
    """独立判分：杯号、样品号与工单登记一致。"""
    require(expected == observed, "binding-mismatch")
    return ok(1, binding=observed)


def chem14(values, limit):
    """独立判分：平行结果的相对极差在限内。"""
    require(len(values) >= 2 and min(values) > 0, "too-few-replicates")
    mean = sum(values) / len(values)
    spread = (max(values) - min(values)) / mean
    require(spread <= limit, "replicates-disagree")
    return ok(mean, spread=spread, replicates=len(values))


def chem15(measured, known, limit):
    """独立判分：质控样测值与已知值一致。"""
    require(abs(measured / known - 1) <= limit, "control-failed")
    return ok(measured / known - 1, known=known)


def chem16(value, low, high):
    """独立判分：结果在已验证的浓度范围内。"""
    require(low <= value <= high, "outside-validated-range")
    return ok(value)


def chem17(ratio, limit):
    """独立判分：终点后多耗的碱液能由游离氢氧根解释，没有残余极弱酸。"""
    require(ratio <= limit, "residual-weak-acid")
    return ok(ratio, limit=limit)


def chem18(blank_g, seconds, bottle_loss_g, cup_gain_g):
    """独立判分：空白用量合理，两台秤的差能由蒸发解释。"""
    require(-0.02 <= bottle_loss_g - cup_gain_g <= 0.02 + EVAPORATION_MAX * seconds, "scales-disagree")
    require(-0.01 <= blank_g <= BLANK_MAX_G, "blank-implausible")
    return ok(blank_g)


def chem04(mass_mg, target_mg, tolerance_mg):
    """给料停在目标范围内。"""
    require(abs(mass_mg - target_mg) <= tolerance_mg, "solid-out-of-range")
    return ok(mass_mg)


def chem19(readings, limit):
    """独立判分：最后一次冲洗水已干净，且比前一次明显更低。"""
    require(len(readings) >= 2, "too-few-rinses")
    require(readings[-1] <= limit and readings[-1] <= 0.5 * readings[-2] + 1e-4, "probe-not-clean")
    return ok(readings[-1], rinses=len(readings))


def chem20(bound_mmol, limit_mmol):
    """独立判分：可能藏着的极弱酸，其含量上限足够低。没看出异常不等于没有。"""
    require(bound_mmol <= limit_mmol, "hidden-weak-acid-possible")
    return ok(bound_mmol, limit=limit_mmol)


def chem21(evaporation_g_s, leak_share, residual_g):
    """独立判分：碱液瓶失重与杯重的差只由蒸发造成，没有随加液量增长的部分。"""
    require(abs(leak_share) <= LEAK_LIMIT, "leak-or-scale-error")
    require(-5e-5 <= evaporation_g_s <= EVAPORATION_MAX, "evaporation-implausible")
    require(residual_g <= RESIDUAL_LIMIT, "scales-inconsistent")
    return ok(leak_share)


def chem22(values, limit):
    """独立判分：几次空白互相一致。"""
    require(len(values) >= 2 and max(values) - min(values) <= limit, "blanks-disagree")
    return ok(sum(values) / len(values))


ACTIONS = {"CHEM01": chem01, "CHEM02": chem02, "CHEM03": chem03, "CHEM04": chem04}
JUDGES = {"CHEM11": chem11, "CHEM12": chem12, "CHEM13": chem13, "CHEM14": chem14, "CHEM15": chem15,
          "CHEM16": chem16, "CHEM17": chem17, "CHEM18": chem18,
          "CHEM19": chem19, "CHEM20": chem20, "CHEM21": chem21,
          "CHEM22": chem22}


def titration_channel():
    return Channel(ACTIONS, JUDGES)


def titration_digests():
    """加液策略和本模块的指纹，随台账保存。"""
    names = [f"experiments/chemistry/ch1/{n}.py" for n in POLICIES] + ["skills/titration.py"]
    return {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest()[:16] for n in names}


def _attempt(call):
    try:
        return call()
    except Stop as stop:
        reason = str(stop).replace("_", "-")
        raise (Uncertain if str(stop) in CONTRADICTIONS else Failed)(reason) from None


# ---- 技能 ----

def _check_probe(bench, channel, p):
    tau, slope, offset = _attempt(lambda: probe_check(bench.cup(p["vessel"])))
    channel.step("CHEM01", {"response_s": tau, "slowest_s": p.get("slowest_s", 30.0), "slope": slope, "offset_ph": offset})
    found = {"response_s": tau, "slope": slope, "offset_ph": offset}
    return found, found


check_probe = Skill(
    name="check_probe",
    summary="用 pH 4 到 7 的缓冲液阶跃测电极响应时间、斜率和零点，太慢或老化就停。",
    params=(Param("vessel", str), Param("slowest_s", float, "s", 5.0, 30.0, required=False)),
    requires=("vessel-known",),
    ensures=("响应时间已知且在上限内",),
    evidence=("response_s", "slope", "offset_ph"),
    actions=("CHEM01",),
    limits={"响应时间上限_s": 30.0, "斜率": [0.95, 1.03]},
    run=_check_probe,
)


def _clean(bench, channel, p):
    readings = _attempt(lambda: rinse_probe(bench.rinse(p["vessel"]), RINSE_CLEAN))
    channel.step("CHEM19", {"readings": readings, "limit": RINSE_CLEAN}, judge=True)
    bench.mark_clean(p["vessel"])
    return len(readings), {"readings": readings}


clean_probe = Skill(
    name="clean_probe",
    summary="测完缓冲液后逐次浸洗电极，直到冲洗水干净。",
    params=(Param("vessel", str),),
    requires=("vessel-known", "probe-checked"),
    ensures=("带进样品杯的缓冲液可忽略",),
    evidence=("readings",),
    actions=("CHEM19",),
    limits={"冲洗水相对电导上限": RINSE_CLEAN, "最多浸洗次数": 8},
    gaps=("冲洗水电导探头不在器件库里，带液量是假设值。",),
    run=_clean,
)


def _dose_solid(bench, channel, p):
    mass, trace = _attempt(lambda: feed_powder(bench.feeder(p["vessel"]), p["target_mg"], p["tolerance_mg"]))
    channel.step("CHEM04", {"mass_mg": mass, "target_mg": p["target_mg"], "tolerance_mg": p["tolerance_mg"]})
    bench.load_solid(p["vessel"])
    return mass, {"mass_mg": mass, "pulses": trace}


dose_solid = Skill(
    name="dose_solid",
    summary="边称边给固体，从少到多逼近目标，过量或断料就停。",
    params=(Param("vessel", str), Param("target_mg", float, "mg", 200.0, 2000.0),
            Param("tolerance_mg", float, "mg", 5.0, 50.0)),
    requires=("vessel-known", "solid-vessel", "solid-empty"),
    ensures=("固体质量在目标范围内",),
    evidence=("mass_mg", "pulses"),
    actions=("CHEM04",),
    limits={"单次给料_s": [0.05, 20.0], "最多给料次数": 40},
    gaps=("振动给料器不在器件库里，流量、结块和秤滞后都是假设值。",),
    run=_dose_solid,
)


def _weigh(bench, channel, p):
    first, second = bench.weigh(p["vessel"])
    channel.step("CHEM11", {"first_mg": first, "second_mg": second, "target_mg": p["target_mg"],
                            "tolerance_mg": p["tolerance_mg"]}, judge=True)
    return (first + second) / 2, {"first_mg": first, "second_mg": second}


weigh_solid = Skill(
    name="weigh_solid",
    summary="称取基准物，由第二台天平复核。",
    params=(Param("vessel", str), Param("target_mg", float, "mg", 200.0, 2000.0),
            Param("tolerance_mg", float, "mg", 0.1, 50.0)),
    requires=("vessel-known", "solid-vessel", "solid-loaded"),
    ensures=("两台天平一致", "质量在目标范围内"),
    evidence=("first_mg", "second_mg"),
    actions=("CHEM11",),
    limits={"两秤最大差_mg": WEIGH_LIMIT_MG},
    gaps=("给料动作未仿真，只核对称量结果。", "两台天平同向偏差查不出，靠质控样兜底。"),
    run=_weigh,
)


def _dissolve(bench, channel, p):
    cup = bench.cup(p["vessel"])
    _attempt(lambda: dissolve(cup))
    cup.wait(60)  # 刚过阈值时还可能有少量残余，再搅一会儿
    seen = [cup.observe()["turbidity"] for _ in range(3)]
    channel.step("CHEM02", {"turbidity": seen, "limit": 0.003})
    return max(seen), {"turbidity": seen}


dissolve_to_clear = Skill(
    name="dissolve_to_clear",
    summary="搅拌到溶液澄清为止，超时就停。",
    params=(Param("vessel", str),),
    requires=("vessel-known", "solid-vessel"),
    ensures=("连续读数均澄清",),
    evidence=("turbidity",),
    actions=("CHEM02",),
    limits={"时限_s": 600},
    run=_dissolve,
)


def _reader(bench, p, **limits):
    window = max(4.0, 0.5 * (p["response_s"] + 2 * MIX_S))  # 给弱搅拌留余量
    return Bench(bench.cup(p["vessel"]), window, p["slope"], p["offset_ph"], **limits)


PROBE_PARAMS = (Param("response_s", float, "s", 0.1, 30.0), Param("slope", float, "", 0.9, 1.1),
                Param("offset_ph", float, "pH", -1.0, 1.0))


def _blank(bench, channel, p):
    settle = _reader(bench, p, fine=0.03)
    bench.start(p["vessel"])
    cup = bench.cup(p["vessel"])
    curve = _attempt(lambda: extend(cup, settle, blank_curve(cup, settle), 0.02))
    grams, doses = _attempt(lambda: crossing(curve)), len(curve) - 1
    seconds, loss, gain = settle.log[-1]
    masses = {"bottle_loss_g": loss, "cup_gain_g": gain}
    channel.step("CHEM18", {"blank_g": grams, "seconds": seconds, **masses}, judge=True)
    return grams, {"blank_g": grams, "doses": doses, "curve": curve, **masses}


measure_blank = Skill(
    name="measure_blank",
    summary="测出纯水本身消耗的碱液量，供后续扣除。",
    params=(Param("vessel", str), *PROBE_PARAMS),
    requires=("vessel-known", "base-valid", "water-vessel", "probe-clean"),
    ensures=("空白消耗量已知",),
    evidence=("blank_g", "doses", "curve", "bottle_loss_g", "cup_gain_g"),
    actions=("CHEM18",),
    limits={"最多加液次数": 120},
    run=_blank,
)


def _dose(bench, channel, p):
    cup, curve = bench.cup(p["vessel"]), []
    settle = _reader(bench, p)
    known = "expected_ml" in p
    bench.start(p["vessel"])
    bench.mark_dosed(p["vessel"])  # 一旦开始就不能在同一杯重来

    def endpoint(points):
        curve.extend(points)
        (steepest if known else resolved_endpoint)(points)  # 先过原有的曲线检查
        return crossing(points)

    if known:
        call = lambda: titrate(cup, p["expected_ml"], HeuristicV2(0.85, 0.03, 3.0, high=2.0),
                               endpoint, settle=settle, start=0.7,
                               max_g=1.5 * p["expected_ml"])
    else:
        call = lambda: titrate(cup, 0.1, Seek(0.85, 2.0, after=0.06, cautious=True, near=0.03), endpoint, settle=settle, start=1.0,
                               max_g=UNKNOWN_MAX_G)
    grams, doses, _ = _attempt(call)
    if not known:
        before = len(curve)
        _attempt(lambda: extend(cup, settle, curve))
        doses += len(curve) - before
    channel.step("CHEM03", {"points": [list(c) for c in curve], "endpoint_g": grams})
    first = next(i for i, (_, ph) in enumerate(curve) if ph >= END_PH or i == len(curve) - 1)
    ratio = excess_ratio(curve[:first + 1], grams)  # 仍在 pH 10.3 处判断，与原判据一致
    channel.step("CHEM17", {"ratio": ratio, "limit": EXCESS_LIMIT}, judge=True)
    rate, leak, rms = _attempt(lambda: mass_balance(settle.log))
    channel.step("CHEM21", {"evaporation_g_s": rate, "leak_share": leak, "residual_g": rms}, judge=True)
    _, loss, gain = settle.log[-1]
    return grams, {"curve": curve, "doses": doses, "excess_ratio": ratio, "bottle_loss_g": loss,
                   "cup_gain_g": gain, "leak_share": leak, "evaporation_g_s": rate}


dose_to_endpoint = Skill(
    name="dose_to_endpoint",
    summary="按 pH 读数逐次决定加液量，直到越过终点。不给预计用量就从零摸索。",
    params=(Param("vessel", str), *PROBE_PARAMS,
            Param("expected_ml", float, "mL", 1.0, 30.0, required=False)),
    requires=("vessel-known", "base-valid", "not-yet-dosed", "probe-clean"),
    ensures=("终点由曲线确定", "每次加液两台秤一致", "读数稳定后才加下一次"),
    evidence=("curve", "doses", "excess_ratio", "bottle_loss_g", "cup_gain_g", "leak_share", "evaporation_g_s"),
    actions=("CHEM03", "CHEM17", "CHEM21"),
    limits={"单次加液_mL": [0.01, 2.0], "首次加液_mL": "已知用量时为预计用量的 70%",
            "未知样品范围_mol/L": [0.02, 0.1]},
    gaps=("只在仿真里验证过。", "pKa 约 11 以上的极弱酸在终点后看不出来。", "称量前停搅 3 s，搅拌对秤的实际干扰未测。", "蒸发速率按常见室内条件假设。"),
    run=_dose,
)


def _verify(bench, channel, p):
    cup = bench.cup(p["vessel"])
    reading, high = cup.buffer_check(7.0), cup.buffer_check(10.0)
    out = channel.step("CHEM12", {"reading": reading, "reference": 7.0 + p["offset_ph"]}, judge=True)
    return out["value"], {"buffer_error": out["value"], "buffer_10": high}


verify_probe = Skill(
    name="verify_probe",
    summary="滴定后用 pH 7 和 pH 10 标准缓冲液复核电极。",
    params=(Param("vessel", str), Param("offset_ph", float, "pH", -1.0, 1.0)),
    requires=("vessel-known",),
    ensures=("滴定期间电极漂移在限内",),
    evidence=("buffer_error", "buffer_10"),
    actions=("CHEM12",),
    limits={"最大漂移_pH": PROBE_LIMIT},
    run=_verify,
)


def _bind(bench, channel, p):
    seen = bench.identity(p["vessel"])
    channel.step("CHEM13", {"expected": [p["vessel"], p["sample"]], "observed": seen}, judge=True)
    return seen, {"binding": seen}


bind_vessel = Skill(
    name="bind_vessel",
    summary="复读杯号与样品号，核对读数归属。",
    params=(Param("vessel", str), Param("sample", str)),
    requires=("vessel-known",),
    ensures=("杯与样品一一对应",),
    evidence=("binding",),
    actions=("CHEM13",),
    run=_bind,
)

TITRATION_SKILLS = {s.name: s for s in (
    bind_vessel, dose_solid, weigh_solid, check_probe, clean_probe, dissolve_to_clear, measure_blank,
    dose_to_endpoint, verify_probe)}


def titration_catalog():
    return [skill.describe() for skill in TITRATION_SKILLS.values()]
