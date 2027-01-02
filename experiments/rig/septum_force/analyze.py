"""把台架测的力-位移曲线折成器件库的值，并算出要重训哪些。

用法：
    python -m experiments.rig.septum_force.analyze <数据目录>
    python -m experiments.rig.septum_force.analyze --demo     # 合成曲线，先验流程

判据性的三条结论比数值更重要：上尾部有没有越过 9 N、突降是不是普遍存在且高过噪声、
实测区间落不落在 3-10 N 的采购要求内。第三条不满足不是判据的问题，是选型的问题。
"""

import csv
import json
import math
import random
import sys
from pathlib import Path

# 技能的前提：穿透时的力突降要明显高过力噪声，否则判据认不出针已经进去了。
DROP_SIGMA = 5.0
# 器件库的边界：实测穿刺力的上尾部越过这一档，针的 12 N 轴向上限就不能再提。
NEEDLE_BOUND_N = 9.0
# 采购要求的区间，太软同样认不出穿透。
BAND_N = (3.0, 10.0)


def read_trial(path):
    """读一个试验文件：# 开头的是元数据，其余是 t_s,z_mm,force_n。"""
    meta, rows = {}, []
    for line in Path(path).read_text().splitlines():
        if line.startswith("#"):
            for part in line.lstrip("#").split(","):
                if "=" in part:
                    k, v = part.split("=", 1)
                    meta[k.strip()] = v.strip()
        elif line.strip() and not line.startswith("t_s"):
            t, z, f = (float(x) for x in line.split(","))
            rows.append((t, z, f))
    return meta, rows


def spread(values):
    if len(values) < 2:
        return 0.0
    mid = sum(values) / len(values)
    return math.sqrt(sum((v - mid) ** 2 for v in values) / (len(values) - 1))


def quantile(values, q):
    if not values:
        return None
    xs = sorted(values)
    i = q * (len(xs) - 1)
    lo, hi = int(math.floor(i)), int(math.ceil(i))
    return xs[lo] if lo == hi else xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def one_curve(rows, baseline_s=2.0):
    """一条曲线上取：噪声、接触点、突降前峰值、突降幅度与宽度、摩擦平台、退针峰值。"""
    if len(rows) < 20:
        return {"ok": False, "why": "too-few-samples"}
    base = [f for t, z, f in rows if t <= baseline_s]
    if len(base) < 10:
        return {"ok": False, "why": "no-baseline"}
    zero, noise = sum(base) / len(base), spread(base)
    if noise <= 0:
        return {"ok": False, "why": "flat-baseline"}

    # 进给段与退针段按位移方向分开。
    top = max(range(len(rows)), key=lambda i: rows[i][1])
    push, back = rows[: top + 1], rows[top:]

    touch = None
    for t, z, f in push:
        if f - zero > DROP_SIGMA * noise:
            touch = z
            break
    if touch is None:
        return {"ok": False, "why": "no-contact"}

    # 突降：相邻两点的最大跌幅（按力，不按斜率，便于和噪声直接比）。
    drop, drop_at, peak_before = 0.0, None, 0.0
    run_peak = 0.0
    for (t0, z0, f0), (t1, z1, f1) in zip(push, push[1:]):
        run_peak = max(run_peak, f0 - zero)
        if f0 - f1 > drop:
            drop, drop_at, peak_before = f0 - f1, z0, run_peak
    if drop_at is None:
        return {"ok": False, "why": "no-drop"}
    # 突降没有高过噪声，就定位不了穿透那一刻，这条曲线给不出穿刺力。
    # 机台太软或膜太软都会这样，此时报「读不出来」，不要把噪声里的最大跌幅当成穿透。
    if drop <= DROP_SIGMA * noise:
        return {"ok": False, "why": "no-clear-drop", "noise_n": noise,
                "drop_n": drop, "drop_sigma": drop / noise}

    after = [f - zero for t, z, f in push if z > drop_at + 0.2]
    plateau = sum(after) / len(after) if after else None
    pull = max((zero - f for t, z, f in back), default=0.0)

    return {"ok": True, "noise_n": noise, "touch_mm": touch,
            "puncture_n": peak_before, "drop_n": drop, "drop_sigma": drop / noise,
            "friction_n": plateau, "withdraw_n": pull,
            "depth_mm": max(z for t, z, f in push) - touch}


def group_of(meta):
    if meta.get("aging", "none") not in ("none", ""):
        return "aged"
    if int(meta.get("pierce_index", 1)) > 1:
        return "repierce"
    if float(meta.get("rate_mm_s", 0.1)) != 0.1:
        return "rate"
    return "baseline"


def summarize(trials):
    out = {}
    for name, rows in trials.items():
        good = [r for r in rows if r["ok"]]
        if not good:
            out[name] = {"n": len(rows), "usable": 0}
            continue
        forces = [r["puncture_n"] for r in good]
        out[name] = {
            "n": len(rows), "usable": len(good),
            "puncture_p05_n": round(quantile(forces, 0.05), 3),
            "puncture_median_n": round(quantile(forces, 0.5), 3),
            "puncture_p95_n": round(quantile(forces, 0.95), 3),
            "puncture_max_n": round(max(forces), 3),
            # 读得出穿透的比例：分母是这一组做过的全部试验，不是能读出来的那些。
            "readable_share": round(len(good) / len(rows), 3),
            "unreadable": sorted({r.get("why", "") for r in rows if not r["ok"]} - {""}),
            "drop_sigma_median": round(quantile([r["drop_sigma"] for r in good], 0.5), 1),
            "withdraw_p95_n": round(quantile([r["withdraw_n"] for r in good], 0.95), 3),
            "depth_median_mm": round(quantile([r["depth_mm"] for r in good], 0.5), 2),
        }
    return out


def verdicts(summary):
    """三条判据性结论。没有基准组就什么也别断言。"""
    base = summary.get("baseline")
    if not base or not base.get("usable"):
        return {"ready": False, "why": "no-usable-baseline-trials"}
    p95, top = base["puncture_p95_n"], base["puncture_max_n"]
    return {
        "ready": True,
        "needle_limit_can_stay": p95 <= NEEDLE_BOUND_N,
        "needle_limit_note": (f"上尾部 {p95} N 在 {NEEDLE_BOUND_N} N 之内，针的 12 N 上限可以维持"
                              if p95 <= NEEDLE_BOUND_N else
                              f"上尾部 {p95} N 越过 {NEEDLE_BOUND_N} N：不能再提针的上限，"
                              f"只能换粗针或换软膜"),
        "breakthrough_is_readable": base["readable_share"] >= 0.95,
        "breakthrough_note": (f"{int(base['readable_share'] * 100)}% 的试验读得出穿透"
                              f"（突降高过噪声 {DROP_SIGMA} 倍），突降中位数 "
                              f"{base['drop_sigma_median']} 倍噪声"),
        "inside_purchase_band": BAND_N[0] <= base["puncture_p05_n"] and base["puncture_p95_n"] <= BAND_N[1],
        "band_note": f"实测 5-95 分位 {base['puncture_p05_n']}-{base['puncture_p95_n']} N，采购要求 {BAND_N[0]}-{BAND_N[1]} N",
        "max_seen_n": top,
    }


def library_values(summary):
    """可以写进 library/parts/lab-v1-sim.json 的值。source 一律 measured。"""
    base = summary.get("baseline")
    if not base or not base.get("usable"):
        return {}
    out = {
        "septum.puncture_force_n": {"range": [base["puncture_p05_n"], base["puncture_p95_n"]],
                                    "source": "measured", "unit": "N",
                                    "note": f"台架实测，{base['usable']} 张新膜，中位数 "
                                            f"{base['puncture_median_n']} N，最大 {base['puncture_max_n']} N"},
        "septum.withdraw_drag_n": {"value": base["withdraw_p95_n"], "source": "measured", "unit": "N",
                                   "note": "退针力的 95 分位，压管力要高过它"},
    }
    if "aged" in summary and summary["aged"].get("usable"):
        a = summary["aged"]
        out["septum.aged_puncture_force_n"] = {
            "range": [a["puncture_p05_n"], a["puncture_p95_n"]], "source": "measured", "unit": "N",
            "note": f"老化件，读得出穿透的比例 {a['readable_share']}"}
    return out


# ---- 同一套夹具上的另外三个量：扣合力、压坏力、翻盖过死点角度 ----
#
# 器件库把这台台架登成了一件 rig-press：一个机架、一套夹具、两只可换的测力计
# （穿刺和扣合用 20 N/0.01 N 的那只，压坏力用 100 N 的那只），外加 1° 的角度读数。
# 20 N 量程装不下 60 N 的压坏力，100 N 量程又看不清穿透那一下突变，所以必须两只。

CELL_RANGE_N = {"20N": 20.0, "100N": 100.0}
# 驱动的力限要落在「扣得上」和「压得坏」之间，而且两头都要留余量。
MARGIN = 1.5


def press_curve(rows, baseline_s=2.0):
    """压盖曲线：扣合那一下是力先升后突降（卡扣过位），压坏是升到顶不再回落。

    判法和穿刺是同一个：看突降，不看峰值。区别在于扣合的突降之后力会回到一个
    低位平台（卡扣已经过位，盖子贴合），而压坏之后力不回落。
    """
    if len(rows) < 20:
        return {"ok": False, "why": "too-few-points"}
    base = [f for t, z, f in rows if t <= baseline_s]
    if not base:
        return {"ok": False, "why": "no-baseline-segment"}
    noise = spread(base)
    if noise <= 0:
        return {"ok": False, "why": "flat-channel"}
    forces = [f for t, z, f in rows]
    top = max(forces)
    at = forces.index(top)
    after = forces[at + 1:]
    if not after:
        return {"ok": False, "why": "no-release-segment"}
    low = min(after)
    drop = top - low
    if drop <= DROP_SIGMA * noise:
        # 力升到顶就不回落：盖子是被压住的，不是扣上的。这既可能是压坏，
        # 也可能是卡扣根本没过位——这两件事靠这一条曲线分不开，要看间隙。
        return {"ok": True, "latched": False, "peak_n": top, "drop_n": drop,
                "drop_sigma": drop / noise, "noise_n": noise}
    return {"ok": True, "latched": True, "peak_n": top, "drop_n": drop,
            "drop_sigma": drop / noise, "noise_n": noise,
            "seated_n": sum(after[-10:]) / len(after[-10:])}


def hinge_angle(rows):
    """翻盖过死点角度：松手之后稳下来的那个角度。量角度即可，不需要力传感。"""
    angles = [a for t, a in rows]
    if len(angles) < 5:
        return {"ok": False, "why": "too-few-points"}
    settled = angles[-5:]
    if spread(settled) > 2.0:
        return {"ok": False, "why": "not-settled"}
    return {"ok": True, "over_centre_deg": sum(settled) / len(settled)}


def press_verdicts(detent_peaks, crush_peaks):
    """压盖这一组的判据性结论。驱动的力限就靠这两个数定。"""
    if not detent_peaks or not crush_peaks:
        return {"ready": False, "why": "need-both-detent-and-crush"}
    detent_hi = quantile(detent_peaks, 0.95)
    crush_lo = quantile(crush_peaks, 0.05)
    ratio = crush_lo / detent_hi if detent_hi else 0.0
    # 力限要高过扣得上的力、低过压得坏的力，两头各留 1.5 倍。
    limit_lo = detent_hi * MARGIN
    limit_hi = crush_lo / MARGIN
    return {
        "ready": True,
        "detent_p95_n": round(detent_hi, 2),
        "crush_p05_n": round(crush_lo, 2),
        "margin_ratio": round(ratio, 2),
        "has_margin": limit_lo <= limit_hi,
        "drive_limit_window_n": [round(limit_lo, 2), round(limit_hi, 2)] if limit_lo <= limit_hi else None,
        "note": (f"驱动力限要落在 {limit_lo:.1f}-{limit_hi:.1f} N"
                 if limit_lo <= limit_hi else
                 f"扣得上的力 {detent_hi:.1f} N 与压得坏的力 {crush_lo:.1f} N 之间放不下两头各 "
                 f"{MARGIN} 倍的余量：这个动作本身没有余量，要改卡扣或改盖子，"
                 f"不是调力限能解决的"),
    }


def retrain_scope():
    """读到这些键的只有穿刺一个装置，所以重训是有界的。"""
    try:
        from experiments.cerebellum.v1.library_params import READS
    except Exception:
        return {"note": "取不到 READS，按报告里的结论：技能级只重跑 pierce，整单整批重跑"}
    keys = {"septum.puncture_force_n", "septum.withdraw_drag_n", "needle.axial_force_limit_n",
            "press.detent_n", "press.crush_n", "lid.over_centre_deg"}
    groups = sorted(g for g, ks in READS.items() if keys & set(ks))
    return {"skills_to_retrain": groups,
            "note": "整单验证要整批重跑，因为一张单要穿 7 个孔，完成率是整单层面的量"}


def demo(n=40, seed=7):
    """合成曲线：只为验证脚本本身，不是数据。"""
    rng = random.Random(seed)
    trials = {}
    for i in range(n):
        force_peak = rng.uniform(2.5, 7.5)
        stiff = rng.uniform(5.0, 40.0)
        noise = 0.05
        rows, t, z, f = [], 0.0, 0.0, 0.0
        for _ in range(200):          # 空走段
            rows.append((t, 0.0, rng.gauss(0.0, noise)))
            t += 0.01
        pierced = False
        while z < 3.0:
            z += 0.01
            f = 0.0 if pierced else min(force_peak, stiff * z)
            if not pierced and f >= force_peak:
                pierced = True
                f = force_peak * 0.15
            rows.append((t, z, (f if pierced else f) + rng.gauss(0.0, noise)))
            t += 0.1
        while z > 0:                  # 退针
            z -= 0.05
            rows.append((t, z, -rng.uniform(0.4, 1.8) + rng.gauss(0.0, noise)))
            t += 0.05
        trials.setdefault("baseline", []).append(one_curve(rows))
    return trials


def main(argv):
    if "--demo" in argv:
        trials = demo()
    else:
        root = Path(argv[1])
        trials = {}
        for path in sorted(root.glob("*.csv")):
            if path.name == "trials.csv":
                continue
            meta, rows = read_trial(path)
            trials.setdefault(group_of(meta), []).append(one_curve(rows))
    summary = summarize(trials)
    report = {"by_group": summary, "verdicts": verdicts(summary),
              "library_values": library_values(summary), "retrain": retrain_scope()}
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return report


if __name__ == "__main__":
    main(sys.argv)
