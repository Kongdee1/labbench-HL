import pytest

from labbench.water_station import Balance, HZ, SCENARIOS, START_WATER, Station, TASK


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_conservation_and_physical_travel(scenario):
    run = Station(scenario).run()
    frames = run["frames"]
    assert all(
        sum(f[k] for k in ("water", "tool", "flight", "inside", "rim", "lost"))
        == START_WATER
        for f in frames
    )
    assert all(sum(d[-1] for d in f["drops"]) == f["flight"] for f in frames)
    assert all(f["tip"][2] > 70 for f in frames if f["stage"] == "transfer")
    assert all(abs(f["tip"][0] - 43) < 0.1 for f in frames if f["flight"])
    assert any(f["flight"] for f in frames)
    assert max(abs(a["tip"][0] - b["tip"][0]) for a, b in zip(frames, frames[1:])) < 2
    assert frames[-1]["stable"] and frames[-1]["tared"]
    assert frames[-1]["flight"] == 0
    assert len(frames) == round(run["simulation_s"] * HZ) + 100


def test_same_seed_and_closed_loop_response():
    a, b = Station(seed=42).run(), Station(seed=7).run()
    assert a == Station(seed=42).run()
    assert a["first"] != b["first"]
    for run in [a, b]:
        assert run["corrections"][0] == TASK.target_ug - run["first"]
        assert not run["failures"]
        assert run["frames"][-1]["stage"] == "pass"


def test_rim_residue_invalidates_apparently_good_weight():
    r = Station("rim").run()
    last = r["frames"][-1]
    assert abs(last["reading"] - TASK.target_ug) <= TASK.tolerance_ug
    assert not last["clean"] and "misdelivery" in r["failures"]
    assert last["inside"] < TASK.target_ug - TASK.tolerance_ug


def test_overfill_does_not_trigger_more_dosing():
    r = Station("over").run()
    assert not r["corrections"] and r["decision"] == "over"
    assert r["frames"][-1]["stage"] == "fail"


def test_balance_does_not_confirm_during_contact():
    b = Balance(42)
    with pytest.raises(ValueError):
        b.tare()
    for _ in range(HZ + 1):
        b.read(0)
    b.tare()
    assert not b.read(0, contact=True)[1]
    assert not b.read(0)[1]


def test_dry_pickup_is_rejected():
    with pytest.raises(RuntimeError, match="Dry pickup"):
        Station().tick(take=3000)
