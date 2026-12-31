from dataclasses import replace

import pytest

from labbench.gravimetry import Evidence, Location as L
from labbench.water_response import (
    ResponseStation,
    Sink,
    WaterLedger,
    recovery_request,
    WASTE_X,
)


def test_two_valid_over_readings_required():
    a = Evidence("B1", 1040000, True, True, True)
    b = replace(a, net_ug=1039000)
    assert recovery_request(a, b) == 39000
    for change in (
        dict(clear_of_tool=False),
        dict(clean_exterior=False),
        dict(stable=False),
        dict(observed_id="B2"),
        dict(net_ug=1010000),
        dict(net_ug=None),
    ):
        bad = replace(a, **change)
        assert recovery_request(a, bad) == recovery_request(bad, a) == 0


def test_isolated_sink():
    inv = WaterLedger(0, inside_target=700)
    moved = (
        inv.move(L.INSIDE, L.TOOL, 200)
        .move(L.TOOL, L.TRANSIT, 200)
        .move(L.TRANSIT, Sink.WASTE, 200)
    )
    assert moved.pan_gain_ug == 500 and moved.waste == 200
    for origin, target in [
        (Sink.WASTE, L.TOOL),
        (L.INSIDE, Sink.WASTE),
        (L.INSIDE, L.SOURCE),
    ]:
        with pytest.raises(ValueError):
            moved.move(origin, target, 1)


@pytest.mark.parametrize(
    "scenario",
    [
        "normal",
        "slow",
        "low",
        "missing",
        "rim",
        "bias",
        "over",
        "false_over",
        "vibration",
    ],
)
def test_cycle_invariants(scenario):
    rule = "C" if scenario in ("over", "false_over") else "B"
    trial = ResponseStation(scenario, 123, rule).run()
    frames = trial["frames"]
    for f in frames:
        assert (
            sum(
                f[key]
                for key in ("water", "tool", "flight", "inside", "waste", "rim", "lost")
            )
            == frames[0]["water"]
        )
        assert f["flight"] == sum(drop[3] for drop in f["drops"])
    assert not frames[-1]["flight"] and not frames[-1]["lost"]
    if scenario in ("low", "missing"):
        assert trial["decision"] == "level"
        assert not any(f["tool"] or f["stage"] == "transfer" for f in frames)
        return
    assert frames[-1]["tool"] == trial["film_ug"]
    for a, b in zip(frames, frames[1:]):
        assert a["water"] >= b["water"] and a["waste"] <= b["waste"]
        if b["waste"] > a["waste"]:
            assert b["stage"] == "dump" and abs(b["tip"][0] - WASTE_X) < 0.1
    if scenario == "rim":
        assert "misdelivery" in trial["failures"]
    if scenario in ("bias", "false_over"):
        assert "mass_error" in trial["failures"]
    if scenario in ("over", "false_over"):
        assert trial["recovery"] and frames[-1]["recovered"] > 0
        assert all(not f["stable"] for f in frames if f["stage"] == "recover")
        assert frames[-1]["stable"]
        if scenario == "over":
            assert not trial["failures"]


def test_delayed_response_and_replay():
    a = ResponseStation("slow", 123, "A").run()
    b = ResponseStation("slow", 123, "B").run()
    assert b == ResponseStation("slow", 123, "B").run()
    assert 0 == a["wait_s"] < b["wait_s"] <= 2
    assert max(f["tool"] for f in a["frames"]) < max(f["tool"] for f in b["frames"])
    wait = [f for f in b["frames"] if f["stage"] == "relax"]
    assert wait[0]["stroke"] == wait[-1]["stroke"]
    assert wait[0]["pressure"] < -0.03 and abs(wait[-1]["pressure"]) < 0.03
    assert wait[-1]["tool"] > wait[0]["tool"]
    assert any(f["flight"] for f in b["frames"] if f["stage"] == "settle")


def test_no_recovery_in_unmodified_pair():
    trial = ResponseStation("over", 123, "B").run()
    assert trial["decision"] == "over" and trial["recovery"] == 0
    assert trial["frames"][-1]["waste"] > 0


def test_invalid_motion_rejected():
    s = ResponseStation()
    s.phase = "dip"
    assert not s._travel_allowed(WASTE_X, 0, 22)
    assert not s._travel_allowed(43, 0, 21)
    s.phase = "dump"
    with pytest.raises(RuntimeError, match="Waste port"):
        s.tick()
