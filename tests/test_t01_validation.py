import numpy as np
import pytest

from validation.t01.run import LOCK, PLAN, frozen
from validation.t01.vision import calibrate, perturb


def test_lock_and_validation_split(monkeypatch):
    policy = frozen()
    assert policy.sha256 == LOCK["policy_sha256"]
    assert len(policy.source) == 5070
    assert len(set(PLAN["arms"])) == 7
    monkeypatch.setitem(PLAN, "seeds", [30, *PLAN["seeds"][1:]])
    with pytest.raises(ValueError, match="development seed"):
        frozen()


def test_frozen_policy_mismatch(monkeypatch):
    monkeypatch.setitem(LOCK, "policy_sha256", "bad")
    with pytest.raises(ValueError, match="Frozen policy mismatch"):
        frozen()


@pytest.mark.parametrize("x", [205, 260])
@pytest.mark.parametrize("side", [0, 1])
def test_view_calibration_occlusion_and_distractor(x, side):
    rgb = np.full((480, 640, 3), 200, np.uint8)
    rgb[234:264, x : x + 20] = [10, 150, 160]
    original = rgb.copy()
    view = calibrate(rgb, side)
    assert view["bounds"] == [x, 234, x + 20, 264]
    assert perturb(rgb, "clean", view) is rgb
    for size in (18, 26):
        changed = perturb(rgb, f"teal{size}", view)
        assert np.any(changed != rgb, axis=2).sum() == size**2
        np.testing.assert_array_equal(
            changed[234:264, x : x + 20], rgb[234:264, x : x + 20]
        )
    for pct in (20, 40):
        changed = perturb(rgb, f"occlude{pct}", view)
        assert (changed[245, :, 0] == 99).sum() == pct // 5
        assert changed[245, x if not side else x + 19, 0] == 99
    np.testing.assert_array_equal(rgb, original)


@pytest.mark.parametrize("pct", [35, 60])
def test_contrast_preserves_geometry_and_midgrey(pct):
    rgb = np.tile(np.array([0, 128, 255], np.uint8), (480, 640, 1))
    frame = perturb(rgb, f"contrast{pct}", {})
    assert frame.shape == rgb.shape and frame.dtype == np.uint8
    assert frame[0, 0, 1] == 128
    assert abs(np.ptp(frame[0, 0]).item() / 255 - pct / 100) < 0.005
    assert frame.flags.c_contiguous


def test_report_requires_exact_pairs_and_lock():
    from benchmark.t01 import MAX_STEPS
    from validation.t01.verify import check_design

    record = dict(
        lock=LOCK,
        plan=PLAN,
        max_steps=MAX_STEPS,
        views=[{}] * 12,
        trials=[dict(arm=a, seed=s) for a in PLAN["arms"] for s in PLAN["seeds"]],
    )
    record["trials"][-1] = record["trials"][0]
    with pytest.raises(ValueError, match="incomplete"):
        check_design(record)


def test_missing_command_is_not_zero_error():
    from validation.t01.verify import diagnostics

    status = dict(grasped=False, stable_s=0)
    frame = {"objects": {k: {"pose": {"xyz_m": [0, 0, 0]}} for k in ("block", "vial")}}
    data = dict(arm="contrast35", seed=0, actions=[], frames=[frame], abort=None)
    score = dict(
        success=False, violations=["timeout"], objects={"vial": status, "block": status}
    )
    record = diagnostics(data, score, {})
    assert record["block_pickup_mm"] is None
    assert record["block_command"] == 0 and "block/no_command" in record["diagnostic"]


def test_projection_on_marker():
    import math
    from validation.t01.verify import aimed_at_marker

    view = dict(distractor_xy=(270, 250))
    f = 240 / math.tan(math.radians(18.5))
    v = -10 / f
    d = 0.814 / (0.61 - 0.7924 * v)
    target = (-50 * d / f, -0.96 + d * (0.7924 + 0.61 * v))
    assert aimed_at_marker(target, view)
    assert not aimed_at_marker((target[0] - 0.05, target[1]), view)


def test_paired_summary_preserves_skipped_attempts():
    from validation.t01.verify import summarize

    rows = []
    for a in PLAN["arms"]:
        for i in range(12):
            ok = a == "clean" or i < 6
            rows.append(
                dict(
                    seed=i,
                    arm=a,
                    success=int(ok),
                    vial_command=1,
                    vial_grasp=1,
                    vial_stable=1,
                    block_command=int(ok),
                    block_grasp=int(ok),
                    block_stable=int(ok),
                    marker_target=0,
                    block_pickup_mm=3 if ok else None,
                    violations="" if ok else "timeout",
                )
            )
    clean, changed, *_ = summarize(rows)
    assert clean["success"] == 12 and clean["lost"] == 0
    assert changed["success"] == changed["lost"] == changed["timeouts"] == 6
    assert not changed["gained"] and changed["block_mean_pickup_mm"] == 3
