"""幅度梯度：每一类故障从多大开始才拦得住，用物理单位写出来。

特殊情况验证只回答「这一档拦不拦得住」。这里把同一个故障按幅度排成一条梯度，
找出误放行率第一次超过 1% 的那一档，这就是该判据的检出下限。
下限比那一档小的故障，技能放行了也不算它失职，只能由器件公差把它挡在外面，
所以每一条都标了对应的器件库键名，可以直接写成公差要求。
"""

import json
from pathlib import Path

from .library_params import params as library_params
from .plants import PLANTS, Port
from policies.cerebellum_v1 import learned

HERE = Path(__file__).parent
SEEDS = 200

# group, 说明, 库键名, 被扫的参数, 梯度, 同时固定的参数
LADDERS = [
    ("pierce", "隔膜穿刺力", "septum.puncture_force_n", "N", "puncture_n",
     [0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 10.0, 11.0, 11.5, 12.0, 15.0], {}),
    ("meter", "针尖挂滴体积", "needle.hang_drop_ul", "µL", "droplet_ul",
     [0.0, 0.03, 0.06, 0.1, 0.2, 0.4, 0.8, 1.5], {}),
    ("meter", "换算系数偏差", "(库里还没有这一项)", "相对", "gain",
     [1.0, 1.005, 1.01, 1.02, 1.025, 1.03, 1.04, 1.05, 1.08, 1.12], {}),
    ("seal", "封膜漏率", "septum.leak_gross_limit_kpa_per_s", "kPa/s", "leak_kpa_per_s",
     [0.0, 0.005, 0.01, 0.013, 0.016, 0.02, 0.025, 0.03, 0.05, 0.15], {}),
    ("rinse", "吸附部分每洗一次的剩余比", "rinse.leave_fraction", "比例", "stuck_factor",
     [0.3, 0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95], {"stuck_share": 0.002}),
    ("thermal", "块体传感器偏置", "block.sensor_bias_c", "°C", "sensor_bias_c",
     [0.0, 0.3, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2, 2.0, 5.0], {}),
    ("curve", "真实扩增幅度", "optics.cycle_noise_rfu_max", "RFU", "amplitude",
     [1.2, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1, 0.06, 0.03, 0.02], {}),
]


def rung(group, knob, value, fixed, seeds):
    table = {g: (dict(v) if isinstance(v, dict) else v) for g, v in library_params().items()}
    table[group][knob] = [value, value]
    for k, x in fixed.items():
        table[group][k] = [x, x]
    out = {"correct": 0, "false-release": 0, "stopped": 0, "damage": 0}
    for seed in seeds:
        plant = PLANTS[group](seed, "normal", table)
        try:
            status, got, _ = learned.POLICIES[group](Port(plant), None)
        except TimeoutError:
            status, got = "failed", None
        if plant.damage:
            out["damage"] += 1
        elif status != "done":
            out["stopped"] += 1
        else:
            out["correct" if plant.truth(got) else "false-release"] += 1
    return out


def sweep(base):
    seeds = list(range(base, base + SEEDS))
    rows = []
    for group, name, key, unit, knob, ladder, fixed in LADDERS:
        steps = [{"value": v, **rung(group, knob, v, fixed, seeds)} for v in ladder]
        bad = [s for s in steps if s["false-release"] > 0]
        # 没有一档漏，所以有意义的边界是另外两条：还能出结果的那一档，和必定拒判的那一档。
        works = [s["value"] for s in steps if s["correct"] >= 0.95 * SEEDS]
        refuses = [s["value"] for s in steps if s["stopped"] + s["damage"] >= SEEDS]
        rows.append({"group": group, "name": name, "library_key": key, "unit": unit,
                     "knob": knob, "fixed": fixed, "steps": steps,
                     "first_leak": bad[0]["value"] if bad else None,
                     "works": works, "always_refuses": refuses,
                     "damage": sum(s["damage"] for s in steps)})
    return {"seeds": [base, base + SEEDS], "per_rung": SEEDS, "ladders": rows}


if __name__ == "__main__":
    import sys

    data = sweep(int(sys.argv[1]) if len(sys.argv) > 1 else 31_000_000)
    (HERE / "limits.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))
    for r in data["ladders"]:
        print(f"\n{r['name']}  {r['library_key']}  ({r['unit']})")
        for s in r["steps"]:
            print(f"  {s['value']:>8} 对 {s['correct']:>4} 误放行 {s['false-release']:>4} "
                  f"拒判 {s['stopped']:>4} 硬限 {s['damage']:>4}")
