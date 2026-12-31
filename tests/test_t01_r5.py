"""The R5 validation may neither change the policy nor score an incomplete design."""

import numpy as np
import pytest

from validation.t01.vision import calibrate, perturb as reference
from validation.t01_r5.run import LOCK, PLAN, MAX_STEPS, frozen
from validation.t01_r5.verify import check_design
from validation.t01_r5.vision import perturb


def test_frozen_r5_winner(monkeypatch):
    assert (
        frozen().sha256
        == "4692e6de231fea5a6e4c2d3548ae2ee6e0527731ee7205b3aa7821476ff5733d"
    )
    monkeypatch.setitem(LOCK, "selected", "v0")
    with pytest.raises(ValueError, match="policy mismatch"):
        frozen()


@pytest.mark.parametrize("first", [30, PLAN["seeds"][1]])
def test_reject_development_range_and_repeats(monkeypatch, first):
    monkeypatch.setitem(PLAN, "seeds", [first, *PLAN["seeds"][1:]])
    with pytest.raises(ValueError, match="validation seed"):
        frozen()


@pytest.mark.parametrize("x", [211, 270])
def test_decoy_geometry_and_contrast_order(x):
    frame = np.full((480, 640, 3), 200, np.uint8)
    frame[234:264, x : x + 20] = [10, 150, 160]
    original = frame.copy()
    view = calibrate(frame, 0)
    dx, dy = view["distractor_xy"]
    solid = reference(frame, "teal26", view)
    striped = perturb(frame, "teal26_white", view)
    assert np.any(striped != frame, axis=2).sum() == 26**2
    assert np.any(striped != solid, axis=2).sum() == 26 * 4
    assert (striped[dy - 2 : dy + 2, dx - 13 : dx + 13] == 242).all()
    assert np.array_equal(striped[:, x : x + 20], frame[:, x : x + 20])
    assert np.array_equal(
        perturb(frame, "teal26_contrast35", view), reference(solid, "contrast35", view)
    )
    assert np.array_equal(frame, original)


def test_incomplete_design():
    record = dict(
        lock=LOCK,
        plan=PLAN,
        max_steps=MAX_STEPS,
        views=[{}] * 18,
        trials=[dict(arm=a, seed=s) for a in PLAN["arms"] for s in PLAN["seeds"]],
    )
    assert len(record["trials"]) == 108
    record["trials"][-1] = record["trials"][0]
    with pytest.raises(ValueError, match="incomplete"):
        check_design(record)


def test_summary_keeps_pairing_and_failures():
    from validation.t01_r5.verify import summarize

    all_rows = [
        dict(
            seed=seed,
            arm=arm,
            success=int(arm != "teal26_white"),
            vial_command=1,
            vial_grasp=1,
            vial_stable=1,
            block_command=1,
            block_grasp=int(arm != "teal26_white"),
            block_stable=int(arm != "teal26_white"),
            marker_target=int(arm == "teal26_white"),
            block_pickup_mm=2.5,
            collision_ticks=0,
            same_actions_as_clean=int(arm != "teal26_white"),
            violations="timeout" if arm == "teal26_white" else "",
        )
        for arm in PLAN["arms"]
        for seed in PLAN["seeds"]
    ]
    groups = {r["arm"]: r for r in summarize(all_rows)}
    assert groups["clean"]["wilson_low_pct"] == 82.4
    changed = groups["teal26_white"]
    assert changed["lost"] == changed["marker_target"] == changed["timeouts"] == 18
    assert changed["block_missed_grasp"] == 18
    assert not changed["other_violations"]
    with pytest.raises(ValueError, match="Incomplete diagnostics"):
        list(summarize(all_rows[:-1]))
