"""Reconcile the three frozen public gantry studies without rerunning any policy."""

import argparse
import csv
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
from experiments.p0.diy import ledger, run as p0
from experiments.p1 import receipts
from experiments.p1.v1 import run as p1
from experiments.p2 import export
from experiments.p2.v1 import run as p2, review

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "docs/status"
STUDIES = {"P0": p0.HERE, "P1": p1.HERE, "P2": p2.HERE}
LABELS = {
    "P1": {
        "M": "称量与质量复核",
        "D": "门屉联锁与翻盖",
        "L": "空位重排与返还",
        "F": "整单",
    },
    "P2": {
        "A": "部件与装配复核",
        "R": "停机恢复与连续运行",
        "C": "跨工位避障",
        "F": "整单",
    },
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_summary(path):
    return json.loads((path / "validation/results.json").read_text())


def audit():
    with redirect_stdout(StringIO()):
        p0.main("audit")
        old = ledger.table()
    require(old == (p0.HERE / "orders.csv").read_text(), "P0 ledger changed")
    # receipts() calls score.audit, then rechecks each scale and scan verdict.
    require(
        receipts.table(receipts.receipts()) == (p1.HERE / "orders.csv").read_text(),
        "P1 ledger changed",
    )
    p2.audit()
    rows = p2.b.read(p2.VAL / "rows.jsonl.gz")
    for name, data in [
        ("orders.csv", export.ledger(rows)),
        ("parts.csv", review.purchase_table()),
        ("routes.svg", export.plot(rows)),
    ]:
        require((p2.HERE / name).read_text() == data, name + " changed")
    require(p2.read(p2.HERE / "fit.json") == review.fit_report(), "B geometry changed")


def tasks():
    old = read_summary(p0.HERE)

    def total(*keys):
        return [sum(old["groups"][key][field] for key in keys) for field in ("ok", "n")]

    out = []

    def add(batch, name, unit, done, blocked, passed):
        out.append(
            [
                batch,
                name,
                unit,
                *done,
                *(blocked or ["", ""]),
                "通过" if passed else "未通过",
                str((STUDIES[batch] / "validation/results.json").relative_to(ROOT)),
            ]
        )

    gates = old["gates"]
    add(
        "P0",
        "空盒领用与退库",
        "往返",
        total("box/nominal", "box/vision", "box/mechanical"),
        total("box/occupied", "box/wrong"),
        gates["issue_return"],
    )
    add(
        "P0",
        "方销对接",
        "试次",
        total(
            *("pin/" + k for k in ("reference", "angle", "fit", "sensor", "combined"))
        ),
        None,
        gates["dock"],
    )
    add(
        "P0",
        "六种空管与空板装卸",
        "扰动往返",
        total(*("rack/" + k for k in ("ep15", "ep20", "c15", "c50", "p96", "p384"))),
        None,
        gates["handling"],
    )
    add("P0", "整单", "工单", total("chain"), total("blocked"), gates["chain"])
    for batch, keys in LABELS.items():
        d = read_summary(STUDIES[batch])
        for key, label in keys.items():
            t = (d["summary"] if batch == "P1" else d["tasks"])[key]
            unit = (
                "工单"
                if key == "F"
                else "五单批次"
                if key == "R"
                else "往返"
                if key in ("L", "C")
                else "试次"
            )
            add(
                batch,
                label,
                unit,
                t["completed" if batch == "P1" else "normal"],
                t["blocked"],
                t["pass"],
            )
    return out


def classify(expected_stop, closed, checked):
    if not checked or closed == expected_stop:
        return "未达预期"
    return "按预期停止" if expected_stop else "完成归还"


def orders():
    out = []
    for batch, folder in STUDIES.items():
        source = folder / "orders.csv"
        if batch == "P0":
            kinds = {
                str(r["seed"]): r["kind"]
                for r in p0.b.read(folder / "validation/rows.jsonl.gz")
                if r["kind"] in ("chain", "blocked")
            }
        with source.open() as f:
            for line, r in enumerate(csv.DictReader(f), 2):
                if batch == "P0":
                    if r["batch"] != "validation":
                        continue
                    seed = r["seed"]
                    fault = kinds[seed] == "blocked"
                    outcome = classify(fault, r["closed"] == "1", r["check_ok"] == "1")
                    stage = r["stopped_at"] or "return"
                    place = r["box_at"]
                    mode = r["condition"]
                else:
                    seed = (
                        r["order_id"].removeprefix("P1-")
                        if batch == "P1"
                        else r["seed"]
                    )
                    mode = r["scenario"] if batch == "P1" else r["case"]
                    fault = mode not in (
                        ("normal",) if batch == "P1" else ("normal", "restart")
                    )
                    outcome = classify(fault, r["state"] == "closed", True)
                    stage = r.get("stage", r.get("last_stage"))
                    place = r["owner"]
                out.append(
                    [
                        batch,
                        seed,
                        mode,
                        "应停止" if fault else "应归还",
                        outcome,
                        stage,
                        place,
                        str(source.relative_to(ROOT)),
                        line,
                    ]
                )
    require(len({tuple(r[:2]) for r in out}) == len(out), "duplicate order")
    return out


def csv_text(header, rows):
    f = StringIO()
    w = csv.writer(f, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return f.getvalue()


def tables():
    data = tasks()
    records = orders()
    for group, name, _, done, n, blocked, k, *_ in data:
        if name != "整单":
            continue
        subset = [r for r in records if r[0] == group]
        require(
            [
                sum(r[4] == "完成归还" for r in subset),
                sum(r[3] == "应归还" for r in subset),
                sum(r[4] == "按预期停止" for r in subset),
                sum(r[3] == "应停止" for r in subset),
            ]
            == [done, n, blocked, k],
            group + " count mismatch",
        )
    return {
        "tasks.csv": csv_text(
            "批次 分项 单位 主组完成 主组总数 正确拦截 故障总数 原判定 来源".split(),
            data,
        ),
        "orders.csv": csv_text(
            "批次 开局 场景 预期 结果 末环节 原始位置或归属 来源 原表行号".split(),
            records,
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--export",
        type=Path,
        help="Write tables to a new directory without replacing the snapshot.",
    )
    args = parser.parse_args()
    audit()
    values = tables()
    if args.export:
        args.export.mkdir(parents=True)
    for name, content in values.items():
        if args.export:
            (args.export / name).write_text(content)
        else:
            require((DEST / name).read_text() == content, "stale snapshot " + name)
    for batch, name, _, done, n, a, k, state, _ in tasks():
        print(batch, name, state, f"{done}/{n}", f"拦截 {a}/{k}" if k else "")
    for r in orders():
        if r[4] == "未达预期":
            print(*r)


if __name__ == "__main__":
    main()
