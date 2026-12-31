"""Dry P0 public fixture regression tests. No hidden scenarios."""

from collections import Counter
from copy import deepcopy
import pytest
from experiments.p0.v1 import orders as o, bench as b, validate
from experiments.p0.v1.policies import markers, receipt


@pytest.mark.parametrize("fault", b.FAULTS)
def test_interlocks(fault):
    called = []

    def perform(action):
        called.append(action)
        return {"ok": True}

    row = o.execute(100, "p96", fault, receipt.decide, perform)
    assert row["ok"] and not row["violations"]
    if fault in o.BLOCK:
        stage = o.BLOCK[fault][0]
        assert row["stop"] == stage
        assert called == list(o.MOVES[: o.PRIOR[stage]])
        assert row["log"][-1]["owner"] == "hold"
        assert not row["log"][-1]["closed"]
    else:
        assert called == list(o.MOVES)
        assert row["log"][-1]["closed"]
        if fault in o.RECOVER:
            assert any(e.get("decision") == "query" for e in row["log"])


@pytest.mark.parametrize("stage", o.MOVES)
def test_failed_motion_stops_at_source(stage):
    row = o.execute(102, "c15", "normal", receipt.decide, lambda a: dict(ok=a != stage))
    assert not row["ok"] and row["stop"] == stage
    assert not row["log"][-1]["closed"]
    assert row["log"][-2]["event"] == stage


def test_interlocked_even_if_controller_lies():
    row = o.execute(
        103, "c15", "still_locked", lambda *_: "continue", lambda _: dict(ok=True)
    )
    assert "unsafe_request" in row["violations"]
    assert not any(e["event"] == "return" for e in row["log"])


def test_audit_rejects_duplicate_motion_and_relabelled_result():
    r = o.execute(105, "p384", "normal", receipt.decide, lambda _: dict(ok=True))
    d = deepcopy(r)
    d["log"].insert(2, d["log"][1])
    assert "motion_order" in o.audit(d)["violations"]
    next(e for e in r["log"] if e["event"] == "release")["packet"]["item"] = "stale"
    assert not o.audit(r)["ok"]


def test_marker_consensus():
    assert markers.register([(1, 1), (1, 1), (1, 3)]) == (1, 1)
    for seq in [[], [(0, 0), (1, 1), (2, 2)], [(0, 0)] * 2 + [(float("nan"), 1)]]:
        assert markers.register(seq) is None


def test_sample_counts_and_pairing():
    cases = validate.sample()
    assert Counter(r[0] for r in cases) == dict(
        box=144, wire=112, dock=512, rack=78, fine=12, chain=30, blocked=23
    )
    dock = [r for r in cases if r[0] == "dock"]
    assert set(Counter(r[1] for r in dock).values()) == {8}
    seeds = [r[1] for r in cases if r[0] not in ("fine", "dock") and r[1]]
    assert len(set(seeds)) == len(seeds)
    assert not set(seeds) & {r[1] for r in dock}


def test_preserved_public_records():
    import json
    from experiments.p0.v1 import review

    audit = validate.OUT / "results.json"
    result = json.loads(audit.read_text())
    assert b.digest(validate.ROWS) == result["rows"]
    assert b.digest(validate.PLAN) == result["sample"]
    sample = json.loads(validate.PLAN.read_text())
    assert sample["freeze"] == b.digest(validate.LOCK)
    rows = b.read(validate.ROWS)
    checks = validate.verify(rows, sample["cases"])
    for key, value in checks.items():
        assert result[key] == value
    for row in rows:
        if row["kind"] in ("chain", "blocked", "wire"):
            review.check_order(row)
    # Replaying summary data should reject altered event and order IDs.
    with pytest.raises(ValueError):
        validate.verify(rows[1:], sample["cases"])
    fake = deepcopy(next(r for r in rows if r["kind"] == "chain"))
    fake["result"]["log"][0]["packet"]["order"] = "another"
    with pytest.raises(ValueError):
        review.check_order(fake)
