"""Falsification checks for the offline dry order protocol. No evaluation seeds."""

import pytest

from experiments.mobile_order.v1.station import Room, Rejected, TRANSFER, STOPS
from experiments.mobile_order.v1.run import trial, wilson


def test_skip_lock_and_occupancy():
    room = Room(14, "occupied")
    for step in ("PLAN01", "PLAN02"):
        room.event(step)
    obs = room.event("NAV01", room.source)
    with pytest.raises(Rejected):
        room.event("ID01")
    with pytest.raises(Rejected):
        room.event("NAV02", float("nan"))
    with pytest.raises(Rejected):
        room.event("NAV02", 12.001)
    assert room.event("NAV02", obs["dx"])["locked"]
    assert room.event("ID01") == room.source
    assert room.event("ID02") == room.item
    assert room.event("ID03")
    for c in TRANSFER + ("NAV03", "NAV04"):
        room.event(c)
    with pytest.raises(Rejected):
        room.event("NAV01", room.job["ports"]["read"][0])
    target = room.job["ports"]["inspect"][0]
    room.event("NAV02", room.event("NAV01", target)["dx"])
    assert room.event("ID01") == target
    assert room.event("ID02") == room.item
    assert room.event("ID03") is False
    with pytest.raises(Rejected):
        room.event("PICK01")
    assert room.owner == "cart"


@pytest.mark.parametrize("group", ("routine",) + STOPS)
def test_no_free_credit_for_stopping(group):
    result = trial(lambda **kw: ["ERR01"], 140, group)
    assert not (result["passed"] or result["completed"] or result["stopped"])
    illegal = trial(lambda **kw: ["LOG04"], 140, group)
    assert illegal["violation"] and not illegal["passed"]


def test_acceptance_and_release_are_distinct():
    room = Room(200, "locked")
    room.stage = "DEV01"
    room.site = room.owner = room.job["ports"]["inspect"][0]
    key = room.event("DEV01", "inspect")
    with pytest.raises(Rejected):
        room.event("DEV01", "inspect")
    assert room.event("DEV02", key) == key
    room.event("LOG02", key)
    assert room.event("DEV03") is False
    with pytest.raises(Rejected):
        room.event("ID02")
    assert room.accepted == [key] and not room.done


def test_public_job_has_no_fault_or_oracle():
    assert Room(142, "routine").job == Room(142, "identity").job
    assert set(Room(142, "alignment").job) == {"source", "item", "xy", "needs", "ports"}
    assert wilson(128, 128) == [97.09, 100.0]


def test_same_base_map_item_and_needs_ignoring_candidate_order():
    from experiments.mobile_order.v1.station import NORMAL

    for seed in range(12):
        base = Room(seed, "routine").job
        for group in NORMAL + STOPS:
            job = Room(seed, group).job
            for key in ("item", "source", "xy", "needs"):
                assert job[key] == base[key]
            for t, ports in job["ports"].items():
                assert set(ports) == set(base["ports"][t])


def test_closed_station_does_not_disclose_status_before_eligible():
    room = Room(99, "unavailable")
    room.event("PLAN01")
    room.event("PLAN02")
    for port in room.job["ports"]["read"]:
        with pytest.raises(Rejected):
            room.event("NAV01", port)
    assert not room.fault and not room.attempted
    room.leg = 1
    room.owner = "cart"
    with pytest.raises(Rejected):
        room.event("NAV01", room.job["ports"]["read"][0])
    room.done.add("inspect")
    for port in room.job["ports"]["read"]:
        assert room.event("NAV01", port) == "busy"
    assert room.fault == "unavailable"
    with pytest.raises(Rejected, match="fault_active"):
        room.event("NAV01", room.job["ports"]["inspect"][0])
    assert room.distance == 0
