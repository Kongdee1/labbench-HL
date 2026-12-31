"""Hand-constructed counterexamples, not performance measurements."""

from dataclasses import replace

import pytest

from labbench.gravimetry import (
    Evidence,
    Inventory,
    Location as L,
    Material,
    Receiver,
    Task,
    review,
)

TASK = Task(Material.LIQUID, Receiver.BEAKER, "B1", 1_000_000, 10_000, 2_000_000)
READING = Evidence("B1", 1_000_000, True, True, True)


def loaded():
    return (
        Inventory(2_000_000)
        .move(L.SOURCE, L.TOOL, 1_000_000)
        .move(L.TOOL, L.TRANSIT, 1_000_000)
    )


def test_exterior_can_fool_both_scales():
    clean = loaded().move(L.TRANSIT, L.INSIDE, 1_000_000)
    dirty = (
        loaded().move(L.TRANSIT, L.INSIDE, 980_000).move(L.TRANSIT, L.OUTSIDE, 20_000)
    )
    assert clean.source == dirty.source
    assert clean.pan_gain_ug == dirty.pan_gain_ug == READING.net_ug
    assert clean.audit(TASK, "B1", READING) == ()
    assert dirty.audit(TASK, "B1", READING) == ("misdelivery", "mass_error")
    assert review(TASK, replace(READING, clean_exterior=None)) == "inspect"


def test_partial_receipt_and_second_delivery():
    task = replace(TASK, material=Material.GRANULES, receiver=Receiver.FLASK)
    s = loaded().move(L.TRANSIT, L.INSIDE, 960_000).move(L.TRANSIT, L.LOST, 40_000)
    assert review(task, replace(READING, net_ug=s.pan_gain_ug)) == "under"
    s = (
        s.move(L.SOURCE, L.TOOL, 40_000)
        .move(L.TOOL, L.TRANSIT, 40_000)
        .move(L.TRANSIT, L.INSIDE, 40_000)
    )
    assert s.audit(task, "B1", READING) == ("misdelivery",)
    assert sum(vars(s).values()) == 2_000_000


def test_remainder_in_tool_is_not_in_flight():
    s = Inventory(2_000_000).move(L.SOURCE, L.TOOL, 1_000_000)
    s = s.move(L.TOOL, L.TRANSIT, 960_000).move(L.TRANSIT, L.INSIDE, 960_000)
    assert review(TASK, replace(READING, net_ug=s.pan_gain_ug)) == "under"
    s = s.move(L.TOOL, L.TRANSIT, 40_000)
    assert "unsettled" in s.audit(TASK, "B1", READING)
    assert not s.move(L.TRANSIT, L.INSIDE, 40_000).audit(TASK, "B1", READING)


def test_wrong_receiver_even_when_reading_looks_right():
    s = loaded().move(L.TRANSIT, L.OTHER, 1_000_000)
    assert "wrong_destination" in s.audit(TASK, "B2", READING)
    assert review(TASK, replace(READING, observed_id="B2")) == "inspect"


@pytest.mark.parametrize(
    "change,expected",
    [
        (dict(stable=False), "wait"),
        (dict(clear_of_tool=False), "wait"),
        (dict(net_ug=None), "wait"),
        (dict(net_ug=1_010_001), "over"),
        (dict(net_ug=990_000), "candidate"),
        (dict(net_ug=-1), "inspect"),
        (dict(clean_exterior=False), "inspect"),
    ],
)
def test_feedback(change, expected):
    assert review(TASK, replace(READING, **change)) == expected


def test_invalid_transfers_and_receiver():
    with pytest.raises(ValueError):
        loaded().move(L.SOURCE, L.INSIDE, 1)
    with pytest.raises(ValueError):
        loaded().move(L.TRANSIT, L.INSIDE, 1_000_001)
    with pytest.raises(ValueError):
        replace(TASK, receiver=Receiver.PIPETTE, material=Material.GRANULES)
    with pytest.raises(ValueError):
        replace(TASK, capacity_ug=1)
