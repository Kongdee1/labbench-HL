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
    p = get("metrics")
    z = get("zero-metrics")
    html = (HERE / "report.template").read_text()
    groups = zip(
        ["water", "slow", "beads", "bursts", "shift"],
        ["常规水样", "慢响应水样", "自由颗粒", "间歇颗粒", "流量突变"],
        strict=True,
    )
    rows = []
    for g, label in groups:
        x = z["test"][g]["guard"]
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
    html = html.replace(
        "@@main@@",
        table("工况 合格  合格率 99%下界 平均绝对误差/mg P95/mg", rows, "间歇颗粒"),
    )
    rows = []
    for a, label in [("a4", "A4"), ("meter", "改进给料"), ("vision", "改进给料＋视觉")]:
        x = p["test"]["bursts"][a]
        rows.append(
            [
                label,
                f'{x["ok"]:,}',
                f'{x["lower99"]:.4%}',
                x["failed"].get("reject", 0),
                x["failed"]["budget"],
                f'{x["avg_time"]:.2f}',
            ]
        )
    html = html.replace(
        "@@paired@@", table("方案 合格 99%下界 拒绝 次数耗尽 平均耗时/s", rows)
    )
    rows = []
    for g, label in [("water", "水样"), ("granules", "颗粒")]:
        x = z["camera"][g]
        rows.append(
            [label, f'{x["n"]:,}', *[f"{x[k]:.3f}" for k in ("mae", "p95", "maximum")]]
        )
    html = html.replace(
        "@@camera@@", table("材料 终帧数量 平均绝对误差 P95 最大绝对误差", rows)
    )
    rows = []
    for g in [
        "bias5",
        "bias10",
        "bias20",
        "bias40",
        "bias80",
        "all",
        "late5",
        "late10",
        "late20",
        "late120",
    ]:
        x = z["faults"][g]
        label = (
            ("迟发" if g.startswith("late") else "常驻")
            + " +"
            + ("120" if g == "all" else g[4:])
        )
        rows.append(
            [
                label,
                f'{x["guard"]["n"]:,}',
                *[f'{x[a]["false_accept"]:,}' for a in ("vision", "zero", "guard")],
                f'{x["guard"]["failed"].get("reject",0):,}',
            ]
        )
    html = html.replace(
        "@@bias@@",
        table("偏高/mg 样本 仅视觉 仅零点 联合误放 联合拒绝", rows, "迟发 +120"),
    )
    rows = []
    for name, prefix, size, commit in [
        ("P2", "", "4,547", "416cd48"),
        ("P2.1", "zero-", "5,356", "d6cffc6"),
    ]:
        plan = get(prefix + "manifest")
        rows.append(
            [
                name,
                commit,
                size,
                *[f"{sum(plan[k].values()):,}" for k in ["test", "faults"]],
                plan["freeze"][:10],
            ]
        )
    html = html.replace(
        "@@audit@@", table("版本 冻结提交 字节 主场景 故障场景 清单SHA-256前缀", rows)
    )
    data = get("examples") + get("zero-examples")
    assert len(data) == 19
    html = html.replace("@@data@@", json.dumps(data, separators=(",", ":")))
    assert "@@" not in html
    (HERE / "index.html").write_text(html)


if __name__ == "__main__":
    main()
