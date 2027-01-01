import csv
from collections import Counter
from io import StringIO
import json
import re

from experiments import status


def test_workflows_count_order_outcomes_separately():
    outputs = status.tables()
    for name, text in outputs.items():
        assert text == (status.DEST / name).read_text()
    rows = list(csv.DictReader(StringIO(outputs["orders.csv"])))
    assert Counter(x["结果"] for x in rows) == {
        "完成归还": 85,
        "按预期停止": 97,
        "未达预期": 1,
    }
    for r in rows:
        if r["结果"] == "未达预期":
            assert (r["批次"], r["末环节"], r["原始位置或归属"]) == (
                "P0",
                "dock",
                "device",
            )
    assert status.classify(True, True, True) == "未达预期"
    assert status.classify(False, False, True) == "未达预期"


def test_report_embeds_actual_ledger_and_results():
    html = (status.DEST / "index.html").read_text()
    data = json.loads(re.search(r"const rows=(.*);", html)[1])
    assert data == list(csv.reader(StringIO(status.tables()["orders.csv"])))[1:]
    md = (status.DEST / "README.md").read_text()
    for batch, name, unit, done, n, stops, k, result, _ in status.tasks():
        assert result == "通过"
        row = next(
            s
            for s in md.splitlines()
            if s.startswith("| ")
            and batch in s
            and (
                name == "整单"
                and "[" in s
                or s.startswith("| " + batch + " " + name + " |")
            )
        )
        assert f"{done}/{n}" in row
        if k:
            assert f"{stops}/{k}" in row
