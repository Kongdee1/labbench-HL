"""Render offline tables, paired graphic and recorded RGB observations."""

from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
m = json.loads((HERE / "metrics.json").read_text())
template = (HERE / "report.template").read_text()
names = dict(
    water="常规水样",
    slow="慢响应水样",
    beads="自由流动颗粒",
    bursts="间歇颗粒",
    shift="途中增益突变",
)


def row(*items, focus=False):
    return (
        ('<tr class="focus">' if focus else "<tr>")
        + "".join(f"<td>{c}</td>" for c in items)
        + "</tr>"
    )


groups, arms, targets, faults = "", "", "", ""
svg = [
    '<svg viewBox="0 0 660 207" role="img" aria-label="配对交付差异，途中增益突变组净增514次，间歇颗粒组净增269次">'
]
svg.append(
    '<path d="M177 22V197" stroke="#BDC1CD"/><g fill="#565E72" font-size="13"><text x="163" y="15" text-anchor="end">少交付</text><text x="188" y="15">多交付（次）</text><text x="648" y="15" text-anchor="end">净变化</text></g>'
)
for i, (g, name) in enumerate(names.items()):
    r = m["adaptive"][g]
    groups += row(
        name,
        f'{r["ok"]:,}',
        f'{r["rate"]:.2%}',
        f'{r["lower99"]:.4%}',
        f'{r["mae"]:.3f}',
        focus=g == "bursts",
    )
    pair = m["paired_by_group"][g]
    left, right = pair.get("01", 0), pair.get("10", 0)
    y = 42 + i * 34
    svg.append(
        f'<g fill="#242633" font-size="14"><text x="0" y="{y+5}">{name}</text><rect fill="#565E72" x="177" y="{y-6}" width="{right*.73}" height="12"/><text x="{185+right*.73}" y="{y+5}">{right}</text><text x="648" y="{y+5}" text-anchor="end">+{right-left}</text></g>'
    )
    if left:
        svg.append(
            f'<rect fill="#A6473B" x="{177-left*.73}" y="{y-6}" width="{left*.73}" height="12"/><text x="{170-left*.73}" y="{y+5}" text-anchor="end" fill="#A6473B" font-size="14">−{left}</text>'
        )
svg.append("</svg>")
for key, label in zip(
    ("once", "proportional", "adaptive"), ("一次给料", "固定比例", "自适应")
):
    r = m[key]["total"]
    arms += row(
        label,
        f'{r["ok"]:,}',
        f'{r["rate"]:.3%}',
        f'{r["mae"]:.3f} mg',
        f'{r["avg_time"]:.3f} s',
        r["false_accept"],
        focus=key == "adaptive",
    )
for t, r in m["by_target"].items():
    targets += row(
        f"{int(t)//1000:,}",
        f'{r["ok"]:,} / {r["n"]:,}',
        *(f"{r[k]:.3f}" for k in ("bias", "mae", "p95")),
    )
for k, label in zip(
    ("main", "both", "all", "blank", "rim", "wrong"),
    (
        "主秤偏高",
        "两路秤盘同时偏高",
        "三路同时偏高",
        "工具读数缺失",
        "外壁挂料",
        "错杯",
    ),
):
    r = m["faults"][k]
    faults += row(
        label,
        r["ok"],
        r["failed"].get("reject", 0),
        r["false_accept"],
        r["false_reverse"],
        focus=k == "all",
    )
for tag, value in dict(
    ARMS=arms,
    TARGETS=targets,
    GROUP_ROWS=groups,
    FAULTS=faults,
    CHART="".join(svg),
    EXAMPLES=(HERE / "examples.json").read_text(),
).items():
    template = template.replace("@@" + tag + "@@", value)
assert "@@" not in template
(HERE / "index.html").write_text(template)
