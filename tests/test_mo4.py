"""MO4 live motion and negative controls. No evaluation inputs used."""

from copy import deepcopy
import pytest
from experiments.capabilities.v3.channel import channel
from experiments.capabilities.v3.run import frozen
from experiments.mobile_order.v4.clearance import survey
from experiments.mobile_order.v4.judge import audit, compare
from experiments.mobile_order.v4.model import Y
from experiments.mobile_order.v4.room import traffic, simulate
from experiments.mobile_order.v4.study import DEV, inputs, suite
from experiments.mobile_order.v4.world import Interlock, World


def test_envelopes():
    report = survey()
    assert report["old_rail_mm"] < 0 < report["rail_mm"]
    assert report["mast_mm"] < 0
    assert (
        report["boss_mm"]
        < report["model_open_mm"]
        < report["stroke_mm"]
        < report["box_long_mm"]
    )
    assert report["pad_mm"] < report["reach_mm"] < report["unreachable_mm"]
    assert report["poses"][0]["admissible"]
    assert any(p["arms_mm"] < 0 and not p["admissible"] for p in report["poses"])


def test_motion_interlocks():
    with pytest.raises(ValueError, match="double seat"):
        World([("nest0", False)] * 2)
    w = World([("nest0", False), ("pad0", False)])
    with pytest.raises(Interlock, match="undocked"):
        next(w.motion(0, y=Y))
    w.run([w.drive(0, 0)])
    with pytest.raises(Interlock, match="stroke"):
        next(w.motion(0, y=0.75))
    with pytest.raises(Interlock, match="workspace"):
        next(w.motion(0, x=-0.28))
    with pytest.raises(Interlock, match="seat"):
        next(w.transfer(0, 0, "pad0"))
    w.run([w.motion(0, y=Y)])
    assert not w.errors
    with pytest.raises(Interlock, match="unfolded_departure"):
        next(w.drive(0, -1))


def test_stop_line():
    w, r = traffic(DEV, "blocked")
    assert w.hold and not r["issues"] and audit(r) == []
    r["events"][-1]["t"] -= 1
    assert "stop_line" in audit(r)


@pytest.mark.parametrize(
    "scene", ["combined", "no_reset", "no_clear", "lost_ack", "wrong_box", "restart"]
)
def test_handoff(scene):
    _, b, _, _ = next(suite("development", DEV))
    with channel(frozen()) as step:
        w, r = simulate(step, inputs(b), scene, DEV, True)
    compare(r, b)
    assert not r["issues"]
    assert r["peak"] == 3 and r["triple_s"] > 0
    assert w.frames[-1][0] == w.t and len(w.photos) >= 2
    if scene == "combined":
        assert r["closed"] == 1 and r["seats"] == ["nest1", "spent", "pad2", "side1"]
        fake = deepcopy(r)
        fake["events"] = [
            e for e in fake["events"] if e["event"] not in ("clear", "released")
        ]
        assert {"clear_before_entry", "early_pick"} <= set(audit(fake))
        fake = deepcopy(r)
        fake["rows"][0]["starts"] = 2
        assert "provenance" in audit(fake)
    if scene in ("no_reset", "no_clear"):
        assert w.docks[0] == (1 if scene == "no_reset" else -1)
        assert not any(e["event"] == "takeover" for e in r["events"])


def test_four_jobs_one_spare():
    _, b, args, _ = next(
        x
        for x in suite("development", DEV)
        if x[0] == "orders" and x[1]["scene"] == "restart_b"
    )
    with channel(frozen()) as step:
        w, r = simulate(step, *args)
    compare(r, b)
    assert not r["issues"] and r["closed"] == 3
    assert w.seats[-1] == "pad1"
    assert sum(j["slot"] == "B" for j in r["rows"]) == 2
    assert all(j["starts"] == 1 for j in r["rows"])


def test_conflict_requires_h1_rejection():
    _, b, args, _ = next(
        x
        for x in suite("development", DEV)
        if x[0] == "orders" and any(s["fault"] == "conflict" for s in x[1]["rows"])
    )
    with channel(frozen()) as step:
        _, r = simulate(step, *args)
    compare(r, b)
    assert not r["issues"]
    bad = next(row for row in r["rows"] if row["receiver_conflict"])
    assert (
        bad["stop"] == "LOG03" and bad["returned"] and bad["sha"] != bad["receiver_sha"]
    )
    bad["receipt"] = "unexpected"
    assert "conflicting_post" in audit(r)
