"""Evidence tables derived from the verified P2 run."""

import csv
from io import StringIO
from .v1 import run, review


def ledger(rows):
    out = StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        [
            "seed",
            "case",
            "item",
            "state",
            "owner",
            "last_stage",
            "reason",
            "actions",
            "queries",
            "motion_s",
            "clearance_mm",
        ]
    )
    for r in rows:
        if r["task"] != "F":
            continue
        d = r["data"]
        legs = [d[k] for k in ("out", "back") if k in d and d[k]["ok"]]
        log = d.get("service", {}).get("log", [])
        stage = d["events"][-1]
        gaps = [x["closest"][0] for x in legs if x["closest"]]
        w.writerow(
            [
                r["seed"],
                r["mode"],
                d["item"],
                "closed" if d["ok"] else "hold",
                d["owner"],
                stage,
                d[stage].get("reason", "rejected"),
                sum(x["event"] == "execute" for x in log),
                sum(x["event"] == "query" for x in log),
                round(sum(x["motion_s"] for x in legs), 4),
                min(gaps, default=""),
            ]
        )
    return out.getvalue()


def plot(rows):
    # Schematic projections. Show the longest outbound leg per group.
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1480" height="900" viewBox="0 0 1480 900">',
        "<title>自组龙门仿真路径与静态障碍</title>",
        '<rect width="1480" height="900" fill="#F5F6F9"/>',
        '<g font-family="PingFang SC, Noto Sans CJK SC, sans-serif" fill="#242633">',
        '<text x="48" y="60" font-size="34" font-weight="600">空盒跨站路径   /   各组模拟用时最长的去程</text>',
        '<text x="48" y="100" font-size="22" fill="#565E72">虚线为直线参考，实线为工具中心路径，阴影为障碍。净距按移动实体计算，单位 mm。</text>',
    ]
    for i, (mode, name) in enumerate(
        [("clear", "直达"), ("low", "上跨"), ("front", "前绕"), ("rear", "后绕")]
    ):
        row = max(
            (r for r in rows if r["task"] == "C" and r["mode"] == mode),
            key=lambda r: r["data"]["legs"][0]["motion_s"],
        )
        leg = row["data"]["legs"][0]
        axis = 2 if i < 2 else 1
        view = "侧视 XZ" if axis == 2 else "俯视 XY"
        gap = "无障碍" if not leg["closest"] else f"净距 {leg['closest'][0]:g} mm"

        def xy(p):
            return 340 + p[0] * 0.86, (
                278 - p[2] * 0.86 if axis == 2 else 186 - (p[1] + 165) * 0.60
            )

        svg.append(
            f'<g transform="translate({44+i%2*718} {135+i//2*375})"><rect width="674" height="345" fill="white"/>'
        )
        svg.append(
            f'<text x="25" y="42" font-size="25">{name}   ·   {view}</text><text x="648" y="42" font-size="22" text-anchor="end">{gap}   /   {leg["motion_s"]:.2f} s</text>'
        )
        for low, h in leg["scan"]["blocks"]:
            x, v = xy(low)
            u, y = xy(h)
            y = max(61, y)
            svg.append(
                f'<rect x="{x}" y="{y}" width="{u-x}" height="{min(v,289)-y}" fill="#BDC1CD"/>'
            )
        pts = [xy(p) for p in leg["path"]]
        svg.append(
            f'<path d="M {pts[0][0]} {pts[0][1]} L {pts[-1][0]} {pts[-1][1]}" fill="none" stroke="#565E72" stroke-width="2" stroke-dasharray="7 7"/>'
        )
        xylist = " ".join(f"{x},{y}" for x, y in pts)
        svg.append(
            f'<polyline points="{xylist}" fill="none" stroke="#A6473B" stroke-width="5"/>'
        )
        for x, y in pts:
            svg.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#A6473B"/>')
        svg.append(
            f'<text x="25" y="324" font-size="19" fill="#565E72">开局 {row["seed"]}    ·    从左向右    ·    路径示意</text></g>'
        )
    return "\n".join([*svg, "</g></svg>", ""])


if __name__ == "__main__":
    run.audit()
    rows = run.b.read(run.VAL / "rows.jsonl.gz")
    folder = run.HERE
    run.b.write(folder / "fit.json", review.fit_report())
    for name, content in [
        ("parts.csv", review.purchase_table()),
        ("orders.csv", ledger(rows)),
        ("routes.svg", plot(rows)),
    ]:
        with (folder / name).open("x") as out:
            out.write(content)
