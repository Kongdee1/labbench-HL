"""Reconcile candidate BOM and check pairwise penetration over the B travel box."""

import csv
from io import StringIO
from itertools import combinations, product
from .assembly import inventory, layout, SPEC
from experiments.p0.diy import estimate


def purchase_table():
    rows = inventory()
    rows.extend(
        [
            [
                "P201",
                "独立参考件",
                1,
                "件",
                "模拟标称 10 g",
                "证书、污染和不确定度待核",
                "experiments/p1/v1/mass.py",
            ],
            [
                "P202",
                "模拟设备门与抽屉",
                1,
                "套",
                "门 80 mm 屉 120 mm",
                "驱动、锁及限位开关未选型",
                "experiments/p1/v1/device.py",
            ],
            [
                "P203",
                "干燥翻盖测试件",
                1,
                "件",
                "空件配 B07 和 B08",
                "铰链与弹片实测",
                "experiments/contact/v7/README.md",
            ],
        ]
    )
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["编号", "零件", "数量", "单位", "候选或假设", "待核事项", "来源"])
    writer.writerows(rows)
    return out.getvalue()


def fit_report():
    limits = [(-x / 2, x / 2) for x in SPEC["usable_mm"][:2]] + [
        (2, SPEC["usable_mm"][2] + 2)
    ]
    corners = [
        {n: (p, d) for _, n, p, d in layout.shapes(*corner)}
        for corner in product(*limits)
    ]
    overlaps = []
    contacts = []
    gaps = []
    for a, b in combinations(corners[0], 2):
        clearance = []
        for i in range(3):
            # Relative separation along i is affine in only the corresponding axis.
            offsets = [c[a][0][i] - c[b][0][i] for c in corners]
            half = (corners[0][a][1][i] + corners[0][b][1][i]) / 2
            clearance.append(max(min(offsets), -max(offsets), 0) - half)
        gap = max(clearance)
        if gap < 0:
            overlaps.append([a, b, gap])
        elif gap == 0:
            contacts.append([a, b])
        else:
            gaps.append([gap, a, b])
    return dict(
        parts=len(corners[0]),
        pairs=len(overlaps) + len(contacts) + len(gaps),
        penetration=overlaps,
        touch=contacts,
        smallest_positive_mm=sorted(gaps)[:8],
        estimate=estimate.calculate(SPEC["usable_mm"], SPEC["free_mm_s"]),
    )
