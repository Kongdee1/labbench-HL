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
    t, f = s["test"], s["faults"]
    n = s["total"]["p3"]
    assert all(
        f[g]["p3"]["false_accept"] == f[g]["p3"]["false_reverse"] == 0
        and f[g]["p3"]["failed"] == {"reject": 5000}
        for g in ("late5", "late10")
    )
    content = {
        "count": f'{n["ok"]:,}',
        "min": f'{min(x["p3"]["lower99"] for x in t.values()):.4%}',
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
        x = t[g]["p3"]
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
    rows = []
    for g in ("late5", "late10"):
        rows.append(
            [
                "+" + g[4:] + " mg",
                *[f'{f[g][a]["false_accept"]:,}' for a in ("p21", "nominal", "p3")],
                f'{f[g]["p3"]["failed"]["reject"]:,}',
            ]
        )
    content["comparison"] = table(
        "三路偏高 P2.1误放 细图未标定误放 P3误放 P3拒绝", rows
    )
    m = get("matched")
    rows = []
    for key, label in [
        ("coarse_fixed", "原图＋固定密度"),
        ("coarse_calibrated", "原图＋标定"),
        ("fine_fixed", "细图＋固定密度"),
        ("fine_calibrated", "细图＋标定"),
    ]:
        rows.append(
            [
                label,
                *[
                    f"{m[g][key][k]:.3f}"
                    for g in ("water", "beads")
                    for k in ("mae", "p95")
                ],
            ]
        )
    content["optical"] = table(
        "同一终帧 水样平均 水样P95 颗粒平均 颗粒P95", rows, "细图＋标定"
    )
    rho = s["optical"]["p3"]
    content["density"] = (
        f'标定密度的平均绝对误差为水样 {rho["water"]["density"]["mae"]:.3f} mg/mL、颗粒 {rho["beads"]["density"]["mae"]:.3f} mg/mL。正常组终帧的视觉质量误差最大值分别为 {rho["water"]["maximum"]:.3f} 和 {rho["beads"]["maximum"]:.3f} mg。'
    )
    content["trade"] = (
        f'同样使用细图和 2.5 mg 阈值，固定密度方案在正常组因读数不符拒绝了 {s["total"]["nominal"]["veto"]["conflict"]:,} 次。换成同批标定后，25,000 次中没有新增视觉误拒。'
    )
    later = ["pulse2_5", "pulse2_10", "pulse3_5", "pulse3_10", "beads5", "beads10"]
    assert all(
        f[g]["p3"]["exposed"] == f[g]["p3"]["failed"]["reject"] == 500 for g in later
    )
    content["later"] = "六组共 3,000 次均触发了偏差，全部拒绝，未发生误放行。"
    rows = []
    for g, label in [
        ("late1", "水样迟发 +1 mg"),
        ("late2", "水样迟发 +2 mg"),
        ("late3", "水样迟发 +3 mg"),
        ("late4", "水样迟发 +4 mg"),
        ("miscal", "标定偏高 0.3%"),
        ("combined", "标定偏高且迟发 +5 mg"),
        ("correlated_water", "水样相邻列相关"),
        ("correlated_beads", "间歇颗粒相邻列相关"),
    ]:
        x = f[g]["p3"]
        rows.append([label, x["failed"].get("reject", 0), x["ok"], x["false_accept"]])
    content["limits"] = table(
        "压力条件 拒绝 合格交付 误放行", rows, "标定偏高且迟发 +5 mg"
    )
    content["combined"] = (
        "当参考仪表偏高 0.3% 时，视觉质量也会跟着偏高，可能抵消工作仪表的偏差。叠加 +5 mg 的场景 2 中，目标为 2,000 mg，杯内实有 1,994.847 mg。视觉估计 2,000.996 mg，与工作仪表只差 1.096 mg，程序误放行。"
    )
    content["texture"] = (
        "常规模型中，细图各列的局部表面扰动独立。若每 16 列共享同一扰动，间歇颗粒组有 64/200 次因读数冲突停机。提高像素数能带来多少收益，取决于能观察到多少独立的表面细节。"
    )
    content["failure"] = (
        "正常任务失败的 6 次都在间歇颗粒组，4 次用尽给料次数，2 次由原控制器拒绝。3 次杯内质量已达标但未放行。流量突变组另有 20 次不必要回吸。新旧版在全部正常场景中动作一致。"
    )
    content["others"] = (
        "参考信号缺失、细图遮挡、原相机遮挡和尺度偏大各拒绝 200/200 次。常驻及迟发 +120 mg 的水样各拒绝 5,000/5,000 次。"
    )
    rows = []
    for label, path in [
        ("开发检查", "development"),
        ("正常任务", "archive/test"),
        ("偏差与压力", "archive/faults"),
    ]:
        r = get(path)
        rows.append([label, f'{r["rows"]//3:,}', f'{r["rows"]:,}', r["sha256"][:16]])
    content["evidence"] = table("阶段 场景数 执行记录数 CSV的SHA-256前缀", rows)
    data = get("examples")
    titles = [
        "水样 +5 mg",
        "水样 +10 mg",
        "第二次给料 +5 mg",
        "第三次给料 +10 mg",
        "间歇颗粒 +5 mg",
        "间歇颗粒 +10 mg",
        *names.values(),
        "水样 +120 mg",
        "细图遮挡",
        "迟发 +2 mg 漏检",
        "标定偏高与 +5 mg 漏检",
        "颗粒纹理相关",
        "用尽给料次数",
        "达标未放行",
    ]
    assert len(data) == len(titles)
    content["data"] = json.dumps(data, separators=(",", ":"))
    content["titles"] = json.dumps(titles, ensure_ascii=False)
    html = (HERE / "report.template").read_text()
    for key, value in content.items():
        html = html.replace("@@" + key + "@@", value)
    assert "@@" not in html
    (HERE / "index.html").write_text(html)


if __name__ == "__main__":
    main()
