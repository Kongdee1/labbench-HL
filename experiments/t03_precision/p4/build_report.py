"""Render the offline report from the archived statistics and replay frames."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def get(name):
    return json.loads((HERE / (name + ".json")).read_text())


def table(headers, rows, focus=None):
    th = "".join(f"<th>{x}</th>" for x in headers.split())
    body = ""
    for label, *values in rows:
        style = ' class="focus"' if label == focus else ""
        body += (
            f"<tr{style}><td>{label}</td>"
            + "".join(f"<td>{v}</td>" for v in values)
            + "</tr>"
        )
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def main():
    s = get("metrics")
    v = get("validation-metrics")
    t = v["test"]
    f = {k: z["p41"] for k, z in v["faults"].items()}
    old = s["faults"]
    n = v["total"]
    r = f["correlated_beads"]
    content = {
        "count": f'{n["ok"]:,}',
        "min": f'{min(x["p41"]["lower99"] for x in t.values()):.4%}',
        "mae": f'{n["mae"]:.3f}',
        "conflict": f'{r["veto"].get("conflict",0)/r["n"]:.2%}',
    }
    names = {
        "water": "常规水样",
        "slow": "慢响应水样",
        "beads": "自由颗粒",
        "bursts": "间歇颗粒",
        "shift": "流量突变",
    }
    rows = []
    for g, label in names.items():
        x = t[g]["p41"]
        rows.append(
            [
                label,
                f'{x["ok"]:,}',
                f'{x["rate"]:.2%}',
                f'{x["lower99"]:.4%}',
                f'{x["mae"]:.3f}',
                f'{x["p95"]:.3f}',
            ]
        )
    content["groups"] = table(
        "工况 合格 合格率 99%下界 平均绝对误差/mg P95/mg", rows, "间歇颗粒"
    )
    assert n["failed"] == {"budget": 2} and t["bursts"]["p41"]["ok"] == 4998
    content["failure"] = (
        f'两次未交付都发生在间歇颗粒组，八次给料后仍欠量。全部正常场景中没有误放行。流量突变组还有 {n["false_reverse"]} 次在杯内质量尚未超过上限时回吸，最终均合格。'
    )
    rows = []
    for g, label in [("combined", "开工前 A 已偏高"), ("online", "出料后两项同发")]:
        assert f[g]["false_accept"] == f[g]["false_reverse"] == 0 and f[g]["veto"] == {
            "disagree": 5000
        }
        rows.append(
            [
                label,
                *[f'{old[g][a]["false_accept"]:,}' for a in ("p3", "dual", "p4")],
                f'{f[g]["false_accept"]:,}',
                f'{f[g]["exposed"]:,}',
            ]
        )
    content["comparison"] = table(
        "故障时序 P3误放 仅加B误放 P4误放 P4.1误放 P4.1已出料", rows
    )
    content["common"] = (
        f'A、B 同时偏高 0.3%，工作仪表再偏高 5 mg 时，P4.1 仍误放行 {f["common"]["false_accept"]}/200 次。两份标定值仍然接近，互相比对无法识别共同偏移。单独让 B 偏高或缺失时，两组各拦下 200/200 次。'
    )
    corr = old["correlated_beads"]
    rows = []
    for label, x in [
        ("P3 单标准", corr["p3"]),
        ("仅加标准 B", corr["dual"]),
        ("P4 双标准与拟合", corr["p4"]),
        ("P4.1 独立验证", r),
    ]:
        rows.append(
            [
                label,
                f'{x["veto"].get("conflict",0):,}',
                f'{x["ok"]:,}',
                f'{x["lower99"]:.4%}',
                f'{x["avg_time"]:.2f}',
            ]
        )
    content["grain"] = table(
        "方法 视觉误拒 合格 99%合格率下界 平均耗时/s", rows, "P4.1 独立验证"
    )
    content["restored"] = (
        f'在配对试验中，P3 因视觉冲突拒绝的场景有 {corr["rescued"]:,} 次由 P4 完成交付。P3 已通过的 {corr["paired"]["11"]:,} 次全部保留。P4.1 在新场景中有 1 次视觉误拒，另有 4 次用尽给料次数、2 次原控制器拒绝。'
    )
    content["correlated"] = (
        f'P4.1 共在 {r["repeat_trials"]} 个场景复拍 {r["extra_reads"]} 次。相关颗粒另加 +5 和 +10 mg 偏差时，两组各拦下 1,000/1,000 次。水样两档各拦下 5,000/5,000 次。'
    )
    rows = []
    for law, label in [("uniform", "均匀"), ("gaussian", "高斯"), ("skewed", "偏斜")]:
        healthy = v["patches"][law + "_0"]
        bad = v["patches"][law + "_5"]["p41"]
        rows.append(
            [
                label,
                *[healthy[a]["failed"].get("reject", 0) for a in ("p3", "p4", "p41")],
                bad["false_accept"],
            ]
        )
    content["patches"] = table("起伏分布 P3拒绝 P4拒绝 P4.1拒绝 P4.1误放", rows)
    content["texture"] = (
        "偏斜纹理下，P4.1 的 23 次拒绝含 19 次图像不可用和 4 次读数冲突。另测四分之一画面出现固定凸起时，133/200 次仍因冲突停机，改善不能外推至所有料面。"
    )
    rows = []
    for label, path, arms in [
        ("P4 正常组", "archive/test", 3),
        ("P4 故障及压力组", "archive/faults", 3),
        ("P4.1 正常组", "validation/test", 1),
        ("P4.1 故障及压力组", "validation/faults", 1),
        ("不规则纹理对照", "validation/patches", 3),
    ]:
        record = get(path)
        rows.append(
            [
                label,
                f'{record["rows"]//arms:,}',
                f'{record["rows"]:,}',
                record["sha256"][:12],
            ]
        )
    content["evidence"] = table("阶段 场景数 运行数 CSV的SHA-256前缀", rows)
    examples = get("validation-examples") + get("examples")
    print(len(examples), "replays")
    content["data"] = json.dumps(examples, separators=(",", ":"), ensure_ascii=False)
    html = (HERE / "report.template").read_text()
    for key, value in content.items():
        html = html.replace("@@" + key + "@@", value)
    assert "@@" not in html
    (HERE / "index.html").write_text(html)


if __name__ == "__main__":
    main()
