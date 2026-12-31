"""Regression checks for one H1 carrier, two digital heads and durable receipts."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from experiments.capabilities.v2.jobs import ACTIONS
from experiments.capabilities.v3.channel import channel
from experiments.capabilities.v3.run import frozen
from experiments.device_handoff.v1.audit import check, ledger, NORMAL, STOPS
from experiments.device_handoff.v1.measurement import correct, Rejected
from experiments.device_handoff.v1.ports import Store, connected, result_key
from experiments.device_handoff.v1.study import execute, matrix
from experiments.device_handoff.v1.workflow import Experiment, FAULTS


@pytest.fixture(scope="module")
def step():
    with channel(frozen()) as worker:
        yield worker


@pytest.fixture
def station(tmp_path, step):
    with connected(tmp_path) as port:
        yield step, port, Store(tmp_path)


def test_complete_matrix(station):
    covered = set()
    for settings in matrix(62001):
        run, row, result = execute(*station, settings)
        assert row["ok"], row
        assert row["closed"] == (settings.get("fault") not in STOPS)
        covered.update(e["code"] for e in run.timeline if e.get("ok"))
        if row["closed"]:
            assert set(result["codes"]) == NORMAL and len(result["zones"]) == 8
            assert row["starts"] == 1 and row["returned"] and row["posted"]
            assert result["captured"] == result["received"] == result["local"]["raw"]
        else:
            assert not result["zones"] and not row["posted"]
    assert covered == set(ACTIONS)
    assert len(NORMAL) == 91 and len(FAULTS) == 16


def test_sensor_data_depend_on_delivery_not_target(station):
    a, b = [Experiment(*station, 62002, target=350, multiplier=m).run() for m in (1, 2)]
    first, second = check(a), check(b)
    assert first["ok"] and second["ok"]
    assert a.mobile.item == b.mobile.item
    assert a.mobile.order != b.mobile.order
    assert (
        a.benches["volume"].state["receiver_ul"]
        != b.benches["volume"].state["receiver_ul"]
    )
    assert a.mobile.state["corrected"] != b.mobile.state["corrected"]
    for run, result in ((a, first), (b, second)):
        v = run.benches["volume"]
        data = json.loads(result["captured"])
        assert data["probe"] == run.benches["tooling"].state["wrist"] == v.unit
        assert not (
            {"seed", "truth", "gain", "mass", "field", "receiver_ul", "target"}
            & set(data)
        )
        assert all(
            not e["plant"].get("balance_connected")
            for e in v.trace
            if e["id"].startswith("VOL")
        )
        assert all(
            not ({"seed", "truth", "gain", "balance", "retained_ul"} & set(e["inputs"]))
            for e in v.trace
            if e["id"] != "VOL07"
        )


def test_correction_needs_eight_valid_zones():
    values = {str(i): 0.52 for i in range(8)}
    assert set(correct(values, 0.02, 1.02).values()) == {0.5}
    for invalid in (
        values | {"2": True},
        values | {"1": float("nan")},
        {},
        values | {"X": 0.3},
    ):
        with pytest.raises(Rejected):
            correct(invalid, 0.02, 1.02)
    with pytest.raises(Rejected):
        correct(values, 0.02, 0.02)


def test_reject_duplicate_motion_before_dispatch(station):
    first = Experiment(*station, 62003, fault="timeout").run()
    assert (
        first.stop == "DEV03"
        and first.mobile.state["slots"]["reader"] == first.mobile.item
    )
    second = Experiment(*station, 62003, fault="timeout")
    with pytest.raises(ValueError, match="never repeat"):
        second.run()
    assert not second.timeline
    assert check(first)["ok"]


def test_device_reconnect_same_run_never_rebind(tmp_path):
    request = dict(order="J", item="I", action="J-read", device="D01")
    with connected(tmp_path) as port:
        port.call(
            "fixture",
            "J-read",
            volume=200,
            mass=25,
            field=[1] * 8,
            noise=10,
            fault="start_lost",
        )
        assert port.call("start", "J-read", request=request) is None
    with connected(tmp_path) as port:
        ack = port.call("lookup", "J-read")
        assert ack == port.call("start", "J-read", request=request)
        assert port.call("start", "J-read", request={**request, "item": "X"}) == {
            "error": "conflict"
        }
        assert port.call("complete", "J-read", run="other") == {"error": "run"}
        assert port.call("complete", "J-read", run=ack["run"])["item"] == "I"


def test_after_receipt_writer_process_exits(tmp_path):
    # Terminate the writer after the independent receiver commits but before confirmation.
    code = """
from experiments.device_handoff.v1.ports import Store,digest
import json,os,sys
db=Store(sys.argv[1])
db.begin("J","I")
raw=json.dumps(dict(order="J",item="I",action="J-read",device="D01",run="R",version=1))
db.queue(dict(binding=["J","I","reader"],raw=raw,version="v1",sha=digest(raw)))
mode,_=db.deliver("J",lose_ack=True)
os._exit(81 if mode=="lost" else 82)
"""
    proc = subprocess.run(
        [sys.executable, "-c", code, str(tmp_path)],
        cwd=Path(__file__).resolve().parents[1],
    )
    assert proc.returncode == 81
    store = Store(tmp_path)
    assert not store.get("J")["receipt"]
    mode, ack = store.deliver("J")
    assert mode == "lookup"
    with pytest.raises(ValueError):
        store.confirm("J", [*ack[:2], "bad"])
    store.confirm("J", ack)
    with pytest.raises(ValueError):
        store.close("J")
    with pytest.raises(ValueError):
        store.returned("J", "wrong")
    store.returned("J", "I")
    store.close("J")
    with pytest.raises(ValueError):
        store.close("J")
    with store.receiver() as db:
        assert db.execute("select count(*) from records").fetchone()[0] == 1


def test_conflict_and_corrupt_spool(station):
    run = Experiment(*station, 62004, fault="conflict").run()
    local, device, remote = ledger(run)
    assert run.stop == "LOG03" and local["returned"] and not local["receipt"]
    assert remote["raw"] != local["raw"] == device["raw"]
    assert result_key(remote["raw"]) == result_key(local["raw"])
    store = run.store
    _, ack = store.deliver(run.mobile.order)
    with pytest.raises(ValueError):
        store.confirm(run.mobile.order, ack)
    with store.local() as db:
        db.execute("UPDATE spool SET raw=raw || ' '")
    with pytest.raises(ValueError, match="damaged"):
        store.deliver(run.mobile.order)
    assert "spool" in check(run)["issues"]


@pytest.mark.parametrize(
    "op,bad",
    [
        ("complete", lambda r: {k: v for k, v in r.items() if k != "raw"}),
        (
            "complete",
            lambda r: r | {"raw": json.dumps(json.loads(r["raw"]) | {"item": "alien"})},
        ),
        ("permit", lambda r: r | {"run": "old"}),
        ("permit", lambda r: r | {"clear": False}),
        ("permit", lambda r: r | {"clock": True}),
        ("permit", lambda r: r | {"item": "wrong"}),
    ],
)
def test_bad_interlock_never_moves(station, op, bad):
    step, port, store = station

    class Damaged:
        def call(self, method, *args, **kwargs):
            reply = port.call(method, *args, **kwargs)
            return bad(reply) if op == method else reply

    run = Experiment(step, Damaged(), store, 62005).run()
    assert run.stop and run.mobile.state["inhibited"]
    assert run.mobile.state["slots"]["reader"] == run.mobile.item
    assert not ledger(run)[2] and not check(run)["ok"]


def test_audit_detects_missing_event_and_cross_order_results(station):
    run = Experiment(*station, 62006).run()
    assert check(run)["ok"]
    run.mobile.state["corrected"][run.mobile.item + "-1"] += 0.01
    assert "correction" in check(run)["issues"]
    run.timeline.pop(3)
    assert "clock" in check(run)["issues"]
    with run.store.receiver() as db:
        db.execute("UPDATE records SET raw='wrong file'")
    assert "receipt" in check(run)["issues"]


def test_blocked_gate_is_not_a_restart(station):
    run = Experiment(*station, 62007, fault="jam").run()
    assert run.stop == "gate_jam"
    assert check(run)["ok"]
    assert run.mobile.state["slots"]["nest"] == run.mobile.item
    assert run.benches["recovery"].state["queue"] == ["review"]
    assert "volume" not in run.benches and not ledger(run)[1]


def test_unknown_start_receipt_freezes_without_retry(station):
    step, port, store = station

    class Disconnected:
        def call(self, op, *args, **kwargs):
            reply = port.call(op, *args, **kwargs)
            if op == "start":
                raise ConnectionError("lost link")
            return reply

    run = Experiment(step, Disconnected(), store, 62008).run()
    assert run.stop == "transport" and run.mobile.state["commands"] == 1
    assert run.mobile.state["slots"]["reader"] == run.mobile.item
    assert ledger(run)[1] and not check(run)["ok"]


def test_missing_permission_evidence_fails_audit(station):
    run = Experiment(*station, 62009).run()
    assert check(run)["ok"]
    run.timeline[:] = [e for e in run.timeline if e["event"] != "permission"]
    assert "permission" in check(run)["issues"]
