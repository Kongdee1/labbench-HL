"""把器件库的仿真数值换算成装置参数。数值一律从库里读，不在这里写死。

每一项都记下它来自库里的哪个参数、怎么换算的。库里没有的，在 DERIVED 里写清依据，
并在 gaps() 里列出来，以便向器件库补项，而不是偷偷假设。
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LIB = ROOT / "library/parts/lab-v1-sim.json"

# 库里没有、本轮自行推导的量：名称 -> (依据, 取值)
DERIVED = {
    "curve.noise": "optics.cycle_noise_frac 乘平台幅度，再按 optics.cycle_noise_rfu_max 封顶",
    "meter.collar_false_weight_ul": "主线程实测刚度 1 µm 干涉约 10 g 假重，换成 10,000 µL 当量；"
                                    "库里没有这一项，这是按那条刚度推的",
    "pierce.force_limit_n": ("直接取 needle.axial_force_limit_n", None),
    "pierce.aim_mm": ("常规对中误差。不再按公差的四分之一取，改按器件库登记的对中链折算："
                      "龙门 0.5 + 落座残差 0.43 + 管在孔里 0.1 + 定位销 0.05 + 隔膜中心 0.2，"
                      "最坏情况合计 1.28。仿真里按各项独立、各自在自己的区间内均匀分布抽样，"
                      "所以常见值远小于 1.28，但尾部会贴着它", None),
    "pierce.aim_noise_mm": ("孔位对中读数的噪声，库里没有视觉这一项，按对中公差的十分之一取", None),
    "pierce.stiffness_n_per_mm": ("由穿刺力与隔膜厚度相除得到的弹性近似", None),
    "seal.leak_kpa_per_s": ("合格件的渗漏速率无实测，按粗漏判据的六成以内取", None),
    "seat.accept_offset_mm": ("落座的放行判据。座子改锥孔后 seat.repeatability_mm 变成待实测项"
                              "（圈接触），不能再当已知量，所以判据改由下游定：穿刺的对中公差"
                              "1.3 mm 分三份，落座残差占一份", 0.43),
    "seat.tilt_limit_deg": ("三点全部落座时载体的允许倾角。0.02 mm 的重复精度落在 96 mm 跨距上"
                            "约 0.012°，留一个量级取 0.2°；判据上界由穿刺定：载体高 50 mm，"
                            "倾角 1.5° 就把孔心推出 1.3 mm 的对中公差。库里还没有这个键", 0.2),
    "seat.eject_n": ("把载体推出的力幅，库里只说明了 1.0 N 这一档，按 1.0 N 取", 1.0),

    "curve.*": ("荧光曲线的形状参数与器件无关，仍用本实验的假设", None),

    # 下面五个技能是这一轮新训练的（取管放回、撬盖、压盖、装具移位核对、换接触件）。
    # 它们要的器件参数库里大多还没有，所以在这里写清依据并在 gaps() 里列出来待登记。
    "fetch.tube_width_mm": ("爪子合拢后的开口，按 ep15 管径 10.8 mm 取（holder.bore_mm 11.0 减"
                            "aim.tube_in_bore_mm 的两倍间隙反推）", None),
    "fetch.slot_limit_mm": ("孔位偏移的允许上界。超过它夹爪就斜着夹，蹭伤管肩；"
                            "按 holder.bore_mm 与管径的半径间隙 0.1 mm 的五倍取 0.5 mm，待登记", 0.5),
    "fetch.neighbour_limit_mm": ("邻管被带起的允许上界。管在孔里插深 30 mm（holder.depth_mm），"
                                 "抬起 0.5 mm 仍在孔内，超过就可能带出来，待登记", 0.5),
    "fetch.side_limit_n": ("夹爪侧向力的上界，按 holder.retention_n 3.0 N 的三分之二取，待登记", 2.0),
    "lid.force_limit_n": ("撬盖的力上限，沿用 needle.axial_force_limit_n 的 12 N（同一套驱动），"
                          "铰链自身的承受力待实测", None),
    "lid.over_centre_deg": ("翻盖过死点的角度。实物是 EP 管翻盖，按 70° 取，待实测", 70.0),
    "lid.tube_rise_limit_mm": ("撬盖时管被一起提起的上界，与 fetch 的邻管上界同一依据", 0.5),
    "press.detent_n": ("压回扣合所需的力，按 EP 管翻盖估 8-18 N，待实测", None),
    "press.gap_limit_mm": ("扣合后允许的间隙上界。判的是较大一边，不是平均值；"
                           "按蒸发与污染要求估 0.15 mm，待实测", 0.15),
    "press.crush_n": ("压坏盖子的力，按扣合力上限的三倍估 60 N，待实测", 60.0),
    "fixture.shift_limit_mm": ("装具移位的允许上界。它直接吃对中预算，所以取落座残差预算"
                               "0.43 mm 的七成 0.3 mm，待登记", 0.3),
    "tip.residue_limit_mg": ("换件后允许的残留上界。机械臂线用的是 0.003 mg 量级，"
                             "这里按天平可读性 balance.cup_readability_mg 0.1 mg 的五分之一"
                             "取 0.02 mg——低于它天平自己就读不出来，待和器件库对齐", 0.02),
    "tip.check_mass_mg": ("核对天平用的已知砝码。固定偏置只有拿已知质量去比才看得出来；"
                          "取 100 mg，与残留判据差三个量级，待登记", 100.0),
}


def lib():
    return json.loads(LIB.read_text())["parameters"]


def span(p, key, fallback=None):
    """取区间。单点值就当成宽度为零的区间。"""
    item = p.get(key)
    if item is None:
        return fallback
    if "range" in item:
        return [float(item["range"][0]), float(item["range"][1])]
    return [float(item["value"]), float(item["value"])]


def params():
    p = lib()
    thick = span(p, "septum.thickness_mm")
    force = span(p, "septum.puncture_force_n")
    depth = span(p, "vessel.well_depth_mm")[1]
    carry = span(p, "rinse.carryover_fraction")[1]
    band = span(p, "block.setpoint_band_c")[1]
    ramp = span(p, "block.ramp_rate_c_per_s")
    base = json.loads((Path(__file__).parent / "params.json").read_text())
    out = {k: dict(v) for k, v in base.items() if k not in ("source", "note")}
    out["pierce"].update({
        "thickness_mm": thick,
        "puncture_n": force,
        # 厚度薄、穿刺力大，等效刚度比原假设高得多。
        "stiffness_n_per_mm": [force[0] / thick[1], force[1] / thick[0]],
        "friction_n": [0.1 * force[0], 0.25 * force[1]],
        "bottom_mm": [depth - 0.5, depth],
        "force_limit_n": span(p, "needle.axial_force_limit_n"),
        "withdraw_drag_n": span(p, "septum.withdraw_drag_n", [0.5, 2.0]),
        "retention_n": span(p, "holder.retention_n", [3.0, 3.0]),
        "target_mm": [0.4 * depth, 0.6 * depth],
    })
    out["level"].update({
        "depth_mm": [depth, depth],
        "height_mm": [1.0, 0.45 * depth],
        "dead_mm": [span(p, "vessel.dead_volume_ul")[1] / 3.0, span(p, "vessel.dead_volume_ul")[1] / 3.0],
    })
    press = span(p, "pump.pressure_range_kpa")
    micro = span(p, "pump.micro_pressure_kpa", press)
    out["meter"].update({
        # 计量用细泵 micro-dose；syringe20 只做粗加，本轮不建模。
        "backlash_ul": span(p, "pump.micro_backlash_ul"),
        "resolution_ul": span(p, "pump.micro_resolution_ul"),
        "compliance_ul_per_kpa": span(p, "pump.compliance_ul_per_kpa"),
        "pressure_limit_kpa": [min(abs(micro[0]), micro[1])] * 2,
        # 定位环架住称重路径时的假重。主线程给的实物刚度：1 µm 干涉约 10 g，
        # 这里换成体积当量（1 g 水 = 1000 µL），干涉按 1 µm 起算。
        "collar_false_weight_ul": [10_000.0, 10_000.0],
    })
    gross = span(p, "septum.leak_gross_limit_kpa_per_s")
    out["seal"]["limit_kpa_per_s"] = gross
    # 合格件的渗漏要明确低于判据，否则「常规」这一组里混着真漏。
    out["seal"]["leak_kpa_per_s"] = [0.0, 0.6 * gross[1]]
    # 荧光噪声在库里是比例量，乘以平台幅度换成绝对值。
    frac = span(p, "optics.cycle_noise_frac")
    amp = out["curve"]["amplitude"]
    noise = [frac[0] * amp[0], frac[1] * amp[1]]
    # 库里另给了读数器选型的绝对上限：比例量用于跨读数器比较，绝对上限用于选型，
    # 所以仿真里按两者中更严的一个走。
    cap = span(p, "optics.cycle_noise_rfu_max")
    if cap:
        noise = [min(noise[0], cap[1]), min(noise[1], cap[1])]
    out["curve"]["noise"] = noise
    # 新五个技能：库里有的就从库里读，没有的留在 params.json 并在 DERIVED 里写清依据。
    bore = span(p, "holder.bore_mm")[1]
    clear = span(p, "aim.tube_in_bore_mm")[1]
    out["fetch"].update({
        # 管径由孔径减两倍半径间隙反推，库里没有单列管径这一项。
        "tube_width_mm": [bore - 2 * clear, bore - 2 * clear],
        "side_limit_n": [2.0 / 3.0 * span(p, "holder.retention_n")[1]] * 2,
    })
    out["lid"]["force_limit_n"] = span(p, "needle.axial_force_limit_n")
    # 下面这些键器件库已经登记（提交 091d53a），从库里读，不再用本地假设。
    out["fetch"].update({
        "slot_limit_mm": [span(p, "fetch.slot_limit_mm")[1]] * 2,
        "neighbour_limit_mm": [span(p, "fetch.neighbour_limit_mm")[1]] * 2,
    })
    out["fetch"]["side_limit_n"] = [span(p, "fetch.side_limit_n")[1]] * 2
    out["lid"].update({
        "over_centre_deg": [span(p, "lid.over_centre_deg")[1]] * 2,
        "tube_rise_limit_mm": [span(p, "lid.tube_rise_limit_mm")[1]] * 2,
    })
    out["press"].update({
        "detent_n": span(p, "press.detent_n"),
        "gap_limit_mm": [span(p, "press.gap_limit_mm")[1]] * 2,
        "crush_n": [span(p, "press.crush_n")[1]] * 2,
    })
    out["fixture"]["shift_limit_mm"] = [span(p, "fixture.shift_limit_mm")[1]] * 2
    out["tip"].update({
        # 称量判据，不是洁净度要求。器件库那条线对过口径：0.02 mg 水约 0.02 µL，
        # 对 2 µL 的模板步就是 1% 携带，而 qPCR 能检出个位数拷贝——真正的洁净度要求
        # 远在任何这几台天平的分辨能力之下。所以这一路只抓粗残留，携带靠设计保证。
        "residue_limit_mg": [span(p, "tip.residue_limit_mg")[1]] * 2,
        "check_mass_mg": [span(p, "tip.check_mass_mg")[1]] * 2,
        "weigh_noise_mg": [0.02 * span(p, "balance.cup_noise_mg")[1],
                           0.04 * span(p, "balance.cup_noise_mg")[1]],
    })
    out["seat"].update({
        "friction": [0.1, span(p, "seat.friction_steel")[1] + 0.05],
        "dither_force_n": span(p, "seat.dither_force_n"),
        "dither_hz": span(p, "seat.dither_hz"),
        "repeatability_mm": span(p, "seat.repeatability_mm"),
        "capture_mm": span(p, "seat.capture_mm"),
        # 放置偏差不再按重力捕获范围取：载体是夹爪放下的，兜得住的范围比捕获范围大一个量级。
        # 两个键现在都在库里（器件库那边按 place.py 与龙门重复定位登记为 derived）。
        "cradle_mm": span(p, "seat.cradle_mm"),
        # 导入量：库里已登记为「三点座必须加」的要求，但件还没有。按它建模时要标明
        # 结论是有条件的——没有导入斜面，0.5 mm 的放置散布落在 0.2 mm 的归位范围外。
        # 倒角救不了链路，起决定作用的是入口的旋转对称，所以归位范围直接取库里的 cradle，
        # 不再把倒角另算一份。
        "lead_in_mm": [0.0, 0.0],
        # 放行判据与「重复落座偏差」脱钩：后者是待实测项，前者由穿刺的对中公差分摊而来。
        "accept_mm": [DERIVED["seat.accept_offset_mm"][1]] * 2,
        # 倾角：位移探头只读横向偏差，读不出载体是不是歪着坐住了，所以要第二个量。
        "tilt_limit_deg": [DERIVED["seat.tilt_limit_deg"][1]] * 2,
        "tilt_noise_deg": [DERIVED["seat.tilt_limit_deg"][1] / 10.0] * 2,
        "place_mm": [0.05, span(p, "seat.place_mm")[1]],
    })
    out["pierce"].update({
        "aim_tolerance_mm": span(p, "needle.aim_tolerance_mm"),
        # 弯针判据取库里给的下限，和器件库那边的取法一致，偏保守。
        "bend_limit_n": [span(p, "needle.bend_limit_n")[0]] * 2,
        "aim_noise_mm": [span(p, "needle.aim_tolerance_mm")[1] / 10.0] * 2,
        # 常规对中误差按器件库登记的对中链折算，不再按公差的四分之一拍一个数。
        # 链上各项独立抽样，所以 aim_mm 这里给的是各项上限之和，由装置按链抽样。
        "aim_mm": [0.0, sum(x for x in (
            span(p, "aim.gantry_mm")[1],
            span(p, "seat.accept_offset_mm")[1],
            span(p, "aim.tube_in_bore_mm")[1],
            span(p, "seat.pin_clearance_mm")[1],
            span(p, "aim.septum_centring_mm")[1]) if x)],
    })
    out["thermal"].update({
        "heater_c_per_s": ramp,
        "sensor_bias_c": [-span(p, "block.sensor_accuracy_c")[1], span(p, "block.sensor_accuracy_c")[1]],
        "band_c": [band / 2.0, band / 2.0],
        "ambient_c": [span(p, "coldzone.range_c")[0] + 18.0, span(p, "coldzone.range_c")[1] + 18.0],
    })
    out["rinse"].update({"limit": [carry, carry], "floor": [carry / 4, carry / 3]})
    out["mix"].update({"rate_per_s": [1.0 / span(p, "stirrer.mix_time_constant_s")[1],
                                      1.0 / span(p, "stirrer.mix_time_constant_s")[0]]})
    out["source"] = "library/parts/lab-v1-sim.json"
    out["note"] = "由器件库换算。换算见 library_params.py，库里没有的项见 DERIVED。"
    return out


# 每个装置读了库里的哪些参数。实测值落地后，只需重跑读到那个参数的装置。
READS = {
    "fetch": ["holder.bore_mm", "holder.depth_mm", "holder.retention_n", "aim.tube_in_bore_mm",
              "fetch.slot_limit_mm", "fetch.neighbour_limit_mm", "fetch.side_limit_n"],
    "lid": ["needle.axial_force_limit_n", "lid.over_centre_deg", "lid.tube_rise_limit_mm"],
    "press": ["press.detent_n", "press.gap_limit_mm", "press.crush_n"],
    "fixture": ["fixture.shift_limit_mm"],
    "tip": ["tip.residue_limit_mg", "tip.check_mass_mg", "balance.cup_noise_mg",
            "balance.noise_max_for_residue_mg"],
    "pierce": ["septum.thickness_mm", "septum.puncture_force_n", "vessel.well_depth_mm",
               "needle.axial_force_limit_n", "septum.withdraw_drag_n", "holder.retention_n",
               "needle.aim_tolerance_mm", "needle.bend_limit_n"],
    "level": ["vessel.well_depth_mm", "vessel.dead_volume_ul"],
    "meter": ["pump.micro_backlash_ul", "pump.micro_resolution_ul", "pump.micro_pressure_kpa",
              "pump.compliance_ul_per_kpa"],
    "mix": ["stirrer.mix_time_constant_s"],
    "thermal": ["block.ramp_rate_c_per_s", "block.sensor_accuracy_c", "block.setpoint_band_c",
                "coldzone.range_c"],
    "rinse": ["rinse.carryover_fraction"],
    "seal": ["septum.leak_gross_limit_kpa_per_s"],
    "curve": ["optics.cycle_noise_frac", "optics.cycle_noise_rfu_max"],
    "seat": ["seat.friction_steel", "seat.dither_force_n", "seat.dither_hz",
             "seat.repeatability_mm", "seat.capture_mm", "seat.cradle_mm", "seat.place_mm",
             "needle.aim_tolerance_mm"],
}


def rests_on():
    """逐个装置列出它依赖的库参数及其来源，写进冻结记录和验证结果。"""
    p = lib()
    out = {}
    for group, keys in READS.items():
        out[group] = {k: p[k].get("source", "missing") if k in p else "missing" for k in keys}
    return out


def gaps():
    """器件库还缺、但训练需要的参数。"""
    return {
        "needle vs septum": "已解决：针的轴向上限由 8 提到 12 N，隔膜另加了穿刺力 ≤6 N 的采购要求。"
                            "边界条件：若实测穿刺力超过 9 N，就不能再提上限，只能换粗针或换软膜。",
        "septum.leak_limit_ul_per_h": "蒸发量级的渗漏用压力衰减验不了，须另做 1 小时失重法，本轮未做。",
        "新五个技能的器件参数": "取管放回、撬盖、压盖、装具移位核对、换接触件这五个技能要的"
                                "12 个参数库里还没有（见 DERIVED 里标「待登记」「待实测」的项）。"
                                "其中三项最该先登记：翻盖的过死点角度与扣合力（决定撬盖压盖能不能做），"
                                "以及换件后的残留判据（现在按天平可读性的五分之一取，可能和化学线的口径不一致）。",
    }


if __name__ == "__main__":
    print(json.dumps({"params": params(), "gaps": gaps()}, indent=2, ensure_ascii=False))
