"""Independent integrity and replay controls for the public three-cup line."""

from collections import Counter
from copy import deepcopy
import json

import pytest
from experiments.arm_station.v1 import checks, instruments, orders, policy, study

HERE = study.HERE


@pytest.fixture(scope="module")
def rows():
    return study.read(HERE / "validation")


def test_draw_freeze_and_all_bookings(rows):
    manifest = json.loads(study.FREEZE.read_text())
    assert manifest["inputs"]["files"] == study.inputs()["files"]
    assert manifest["rows"] == study.base.digest(
        HERE / manifest["development"] / "rows.jsonl.gz"
    )
    meta = json.loads((HERE / "validation/meta.json").read_text())
    assert manifest["inputs"] == meta["inputs"]
    assert len(rows) == 49
    assert meta["jobs"] == [list(j) for j in study.jobs("validation")]
    assert meta["jobs"] == [
        [r[k] for k in ("group", "mode", "dt", "seed")] for r in rows
    ]
    assert Counter(r["group"] for r in rows if r["mode"] == "normal") == dict.fromkeys(
        orders.GROUPS, 8
    )
    assert all(r["ok"] == study.status(r) for r in rows)
    assert json.loads((HERE / "validation/summary.json").read_text()) == [
        {k: v for k, v in r.items() if k not in ("log", "stress")} for r in rows
    ]


def test_each_stop_suppresses_later_motion(rows):
    faults = {r["mode"]: r for r in rows if r["mode"] in orders.FAULTS}
    assert set(faults) == set(orders.FAULTS)
    for name, r in faults.items():
        assert not r["closed"] and r["log"][-1]["action"] == orders.FAULTS[name]
        assert not r["log"][-1]["ok"] and len(r["history"]) == int(
            name in orders.SECOND
        )
        assert not any(e["action"] == "close_order" for e in r["log"])
    leak = faults["leak"]["log"]
    assert leak[-1]["lost_mg"] == 6
    assert leak[-1]["net_mg"] == leak[-2]["leg"]["retained_mg"]
    assert faults["estop"]["log"][-1]["reason"] == "estop"
    assert faults["persistent"]["log"][-1]["clean"]["remaining_mg"] == 0.04


def test_trace_challenge_and_controls(rows):
    results = json.loads((HERE / "validation/residue.json").read_text())
    assert results == study.residue()
    assert len(results["legacy"]) == 5
    for case in results["legacy"]:
        assert case["old_false_release"] and case["old_mg"] == 0.04
        assert [s["state"] for s in case["new"]["samples"]] == ["replace", "clear"]
    assert all(
        policy.screening(instruments.inspect(i, "a", 0.04), "a") == "replace"
        for i in range(100)
    )
    for r in rows:
        if r["mode"] in orders.RECOVER:
            clean = next(e["clean"] for e in r["log"] if e["action"] == "screen")
            assert clean["tag"].endswith("path-1") and not clean["remaining_mg"]
            assert r["ok"] and not checks.audit(r)
    assert policy.screening(None, "a") == "evidence"
    assert policy.screening(instruments.inspect(1, "b", 0), "a") == "evidence"
    assert (
        policy.screening(instruments.inspect(1, "a", 0, "sensor"), "a") == "reference"
    )


@pytest.mark.parametrize(
    "case",
    [
        "source",
        "identity",
        "scale",
        "contact",
        "dest",
        "stock",
        "loss",
        "timing",
        "tip",
        "lid",
        "in_flight",
        "tilt",
        "spill",
        "trace",
        "overlap",
        "dose",
        "stale",
    ],
)
def test_audit_rejects_altered_receipt_even_when_marked_successful(rows, case):
    row = deepcopy(next(r for r in rows if r["mode"] == "normal" and r["closed"]))
    assert not checks.audit(row)
    e = {a["action"]: a for a in row["log"] if a["i"] == 0}
    trace = e["dispense"]["case"]["events"]
    if case == "source":
        e["identify"]["source"] = "wrong"
    if case == "identity":
        e["archive"]["cup"] = "wrong"
    if case == "scale":
        e["weigh"]["packets"][1]["gross"] = [52000] * 12
    if case == "contact":
        e["tare"]["packets"][0]["contact"] = True
    if case == "dest":
        e["receive"]["slot"] = 2
    if case == "stock":
        e["dispense"]["source_left"] += 4
    if case == "loss":
        e["receive"]["net_mg"] -= 0.2
    if case == "timing":
        row["seconds"] = row["log"][-1]["t"] = 721
    if case == "tip":
        next(a for a in trace if a["kind"] == "fit")["phase"][2] = 0
    if case == "lid":
        e["close"]["lid"]["latch"] = False
    if case == "in_flight":
        trace[-1]["mg"][1] = 1
    if case == "tilt":
        e["move"]["leg"]["tilt_deg"] = 15
    if case == "spill":
        e["move"]["leg"]["clearance_mm"] = -1
    if case == "trace":
        e["screen"]["clean"]["remaining_mg"] = 0.04
    if case == "overlap":
        e["move"]["leg"]["from_s"] = 0
    if case == "dose":
        trace.insert(-2, deepcopy(next(a for a in trace if a["kind"] == "dose")))
    if case == "stale":
        e["receive"]["packets"][1]["age_s"] = 60
    assert checks.audit(row)


def test_transport_stress(rows):
    stress = next(r["stress"] for r in rows if r["mode"] == "loaded")
    assert [s["leg"]["volume_uL"] for s in stress[:3]] == [25000, 45000, 50000]
    assert all(s["ok"] for s in stress)
    assert not policy.transport_permit(False, 0, 500, 0.9982)
    assert not policy.transport_permit(True, 1.1, 500, 0.9982)
    assert not policy.transport_permit(True, 0, 51000, 0.9982)
