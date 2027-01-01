from copy import deepcopy
from collections import Counter
import sqlite3
import pytest

from experiments.p1 import receipts
from experiments.p1.v1 import run, score
from experiments.p1.v1.policies import adaptive


@pytest.fixture(scope="module")
def rows():
    return run.b.read(run.VAL / "rows.jsonl.gz")


def test_separate_draws_and_integrity(rows):
    sample = run.read(run.VAL / "sample.json")
    dev = run.read(run.HERE / "adaptive/sample.json")["seeds"]
    assert dev == run.read(run.HERE / "base/sample.json")["seeds"]
    assert len(dev) == 209 and not set(dev).intersection(sample["seeds"])
    assert len(rows) == len(set(sample["seeds"])) == 796
    assert all(2**44 <= s < 2**45 for s in sample["seeds"])
    assert [(r["task"], r["mode"]) for r in rows] == list(run.design(False))
    assert [r["seed"] for r in rows] == sample["seeds"]
    report = run.read(run.VAL / "results.json")
    assert run.b.digest(run.VAL / "rows.jsonl.gz") == report["rows"]
    assert run.b.digest(run.VAL / "sample.json") == report["sample"]
    assert run.b.digest(run.VAL / "freeze.json") == sample["freeze"]
    assert all(score.inspect(r) == (True, False) for r in rows)
    counts = Counter(r["task"] + "/" + r["mode"] for r in rows)
    assert {k: [v, v] for k, v in counts.items()} == report["by_mode"]


def test_mass_packets(rows):
    for row in rows:
        if row["task"] == "M":
            m = row["mass"]
            assert (
                adaptive.weigh(m["packets"], m["item"], m["target_mg"]) == m["net_mg"]
            )
    data = deepcopy(rows[0]["mass"])
    a, b = data["packets"]

    def weigh(pair):
        return adaptive.weigh(pair, data["item"], data["target_mg"])

    assert weigh([a, b])
    assert weigh([a, a]) is None
    assert weigh([a]) is None
    b["tare"][0] = float("nan")
    assert weigh([a, b]) is None


def test_device_failure_boundaries(rows):
    for r in rows:
        if r["task"] != "D":
            continue
        d = r["device"]
        if r["mode"] in ("busy", "offline", "estop", "locked"):
            assert not d["log"] and d["locked"]
        if r["mode"] in ("switch", "drawer_block", "door_block"):
            assert "cap" not in d
        if r["mode"] in ("hard_seat", "tight", "rebound"):
            assert [a["stage"] for a in d["log"]] == ["open", "extend"]
            assert not d["ok"] and not d["locked"]
    assert adaptive.drive(0.2, 80, 80, True, False) == "move"
    assert adaptive.drive(0.21, 80, 80, True, True) == "done"
    assert adaptive.drive(0.2, 80, 40, True, True) == "hold"
    assert adaptive.drive(3, 80, 40, False, False) == "hold"


def test_layout_and_ownership(rows):
    for r in rows:
        if "scan" in r:
            s = r["scan"]
            assert (
                adaptive.register(
                    s["before"], s["frames"], r["start"], r["issue"]["direction"][1]
                )
                == s["ok"]
            )
            if not s["ok"]:
                assert "back" not in r and r["owner"] == "station"
        if r["task"] == "L" and r["mode"] in ("wrong", "occupied"):
            assert r["issue"]["moves"] == 0 and r["events"] == ["issue"]
    good = next(r for r in rows if r["task"] == "F" and r["closed"])
    with pytest.raises(ValueError):
        receipts.receipt(good | {"events": ["issue", "back"]})
    with pytest.raises(ValueError):
        receipts.receipt(good | {"owner": "station"})


def test_repeated_receipt_after_restart_and_rollback(rows, tmp_path):
    records = [receipts.receipt(r) for r in rows if r["task"] == "F"]
    assert receipts.table(records) == (run.HERE / "orders.csv").read_text()
    assert Counter(r["state"] for r in records) == {"closed": 24, "hold": 32}
    path = tmp_path / "journal.db"
    assert receipts.persist(path, records[:1]) == 1
    with pytest.raises(ValueError, match="Conflicting"):
        receipts.persist(path, [records[1], records[0] | {"sha256": "changed"}])
    assert receipts.persist(path, records) == 55
    assert receipts.persist(path, records) == 0
    with sqlite3.connect(path) as db:
        assert db.execute("select count(*) from orders").fetchone() == (56,)
