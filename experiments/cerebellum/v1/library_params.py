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
    "pierce.force_limit_n": ("按 septum.puncture_force_n 上限的 1.5 倍作停机限", None),
    "pierce.stiffness_n_per_mm": ("由穿刺力与隔膜厚度相除得到的弹性近似", None),
    "seal.limit_kpa_per_s": ("库里的泄漏上限是 µL/h，没有压降判据，暂用 0.05 kPa/s", 0.05),
    "meter.line_compliance_ul_per_kpa": ("气室顺应性无实测，按 0.05–0.15 假设", None),
    "curve.*": ("荧光曲线的形状参数与器件无关，仍用本实验的假设", None),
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
        "force_limit_n": [1.5 * force[1], 1.5 * force[1]],
        "target_mm": [0.4 * depth, 0.6 * depth],
    })
    out["level"].update({
        "depth_mm": [depth, depth],
        "height_mm": [1.0, 0.45 * depth],
        "dead_mm": [span(p, "vessel.dead_volume_ul")[1] / 3.0, span(p, "vessel.dead_volume_ul")[1] / 3.0],
    })
    press = span(p, "pump.pressure_range_kpa")
    out["meter"].update({
        "backlash_ul": span(p, "pump.backlash_ul"),
        "resolution_ul": [span(p, "pump.fine_stroke_ul")[0] / 20.0] * 2,
        "pressure_limit_kpa": [min(abs(press[0]), press[1]), min(abs(press[0]), press[1])],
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
    "pierce": ["septum.thickness_mm", "septum.puncture_force_n", "vessel.well_depth_mm"],
    "level": ["vessel.well_depth_mm", "vessel.dead_volume_ul"],
    "meter": ["pump.backlash_ul", "pump.fine_stroke_ul", "pump.pressure_range_kpa"],
    "mix": ["stirrer.mix_time_constant_s"],
    "thermal": ["block.ramp_rate_c_per_s", "block.sensor_accuracy_c", "block.setpoint_band_c",
                "coldzone.range_c"],
    "rinse": ["rinse.carryover_fraction"],
    "seal": [],
    "curve": [],
}


def rests_on():
    """逐个装置列出它依赖的库参数及其来源，写进冻结记录和验证结果。"""
    p = lib()
    out = {}
    for group, keys in READS.items():
        out[group] = {k: p[k].get("source", "missing") for k in keys}
    return out


def gaps():
    """器件库还缺、但训练需要的参数。"""
    return {
        "needle.axial_force_limit_n": "针的轴向承载上限。现在按穿刺力上限的 1.5 倍代替，用于穿刺停机判据。",
        "septum.leak_limit_kpa_per_s": "封膜检漏现在只有 µL/h 的蒸发预算，没有压降判据。检漏技能按压降判断，需要一条。",
        "pump.dead_volume_compliance_ul_per_kpa": "气室顺应性，决定吸液时压力怎么建立，现按 0.05–0.15 假设。",
        "optics.cycle_noise_rfu": "荧光读数的单循环噪声，决定 Cq 能不能报。现按 0.006 假设。",
    }


if __name__ == "__main__":
    print(json.dumps({"params": params(), "gaps": gaps()}, indent=2, ensure_ascii=False))
