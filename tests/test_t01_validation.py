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
