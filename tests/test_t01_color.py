"""Isolated synthetic sensor regressions, no previously scored camera frames."""

import sys

import numpy as np
import pytest

from benchmark.isolation import isolated
from discovery.propose_color import propose
from discovery.round4 import PLAN, candidate, check_split, camera, frozen
from labbench.api import Action, Sensors

mac = pytest.mark.skipif(sys.platform != "darwin", reason="macOS sandbox required")


def test_fresh_seeds_and_r3_lock():
    check_split(PLAN)
    assert (
        frozen().sha256
        == "2b81cafc12e4e1cdfe82deb5cf11efe0d74463d5e40141b2d2a9df67c0a6aa49"
    )
    with pytest.raises(ValueError):
        check_split(dict(PLAN, search=PLAN["comparison"][:4]))
    with pytest.raises(ValueError):
        check_split(dict(PLAN, search=[32] + PLAN["search"][1:]))


def test_refine_weaker_condition():
    history = [None, None, ([1, 55], {"contrast35": [1], "teal26": [3]})]
    assert propose(history) == [2, 55]
    history[-1][1]["contrast35"] = [4]
    assert propose(history) == [1, 80]


def synthetic():
    rgb = np.full((480, 640, 3), 200, np.uint8)
    rgb[:20] = 0
    rgb[285:320, 239:260] = (243, 100, 15)
    rgb[231:265, 229:249] = (10, 150, 165)
    rgb[251:256, 229:249] = 255
    return rgb


def targets(policy, rgb):
    with isolated(policy) as act:
        return [act(Sensors(i * 0.02, (0.0,) * 5, (0.0,) * 5, rgb)) for i in (15, 445)]


@mac
@pytest.mark.parametrize("settings", [[1, 55], [2, 55], [1, 80]])
def test_preserves_targets_under_contrast_and_competing_larger_patch(settings):
    rgb = synthetic()
    expected = targets(frozen(), rgb)
    assert expected[0].y < 0 < expected[1].y
    for arm in ("clean", "contrast35", "teal26", "teal26_contrast35"):
        frame = camera(rgb, arm, dict(distractor_xy=(280, 250)))
        assert targets(candidate(settings), frame) == expected


@mac
def test_reject_unstriped_decoy_and_flat_frames():
    rgb = synthetic()
    rgb[231:265, 229:249] = 200
    image = camera(rgb, "teal26", dict(distractor_xy=(280, 250)))
    assert targets(candidate([1, 55]), image)[1] == Action()
    assert targets(candidate([1, 55]), np.full_like(rgb, 127)) == [Action(), Action()]


def test_overlay_recovers_marker_center_without_using_controller_code():
    import math

    from discovery.verify_round4 import targets

    focal = 240 / math.tan(math.radians(37 / 2))
    v = (240 - 247) / focal
    depth = (0.84 - 0.026) / (0.61 - 0.7924 * v)
    actions = [dict(x=0, y=0)] * 1000
    actions[445] = dict(
        x=depth * (280 - 320) / focal, y=-0.96 + depth * (0.7924 + 0.61 * v)
    )
    actions[665] = dict(x=0.17, y=0.075)
    assert targets(actions) == {"block": [280, 247]}
    assert targets([]) == {}


def test_incomplete_comparison_rejected(tmp_path):
    from discovery.round4 import LOCK, MAX_STEPS, VERSION
    from discovery.verify_round4 import verify_design

    partial = dict(
        plan=PLAN,
        lock=LOCK,
        version=VERSION,
        max_steps=MAX_STEPS,
        search=[{}] * 4,
        comparison={"r3": {}},
    )
    with pytest.raises(ValueError, match="incomplete"):
        verify_design(tmp_path, partial)


def test_split_diagnostics_exclude_skipped_commands():
    from discovery.verify_round4 import summarize

    base = dict(
        phase="comparison",
        version="r4",
        arm="contrast35",
        success=0,
        vial_command=1,
        vial_grasp=1,
        vial_stable=1,
        block_command=0,
        block_grasp=0,
        block_stable=0,
        marker_target=0,
        block_pickup_mm=None,
        violations="timeout",
    )
    success = dict(
        base,
        block_pickup_mm=2.5,
        block_command=1,
        block_grasp=1,
        block_stable=1,
        success=1,
        violations="",
    )
    other = dict(success, phase="search", version="v2")
    comparison, search = summarize([base, success, other])
    assert comparison["n"] == 2 and comparison["timeouts"] == 1
    assert comparison["block_mean_pickup_mm"] == 2.5
    assert search["success"] == search["n"] == 1


def test_offline_teal_areas_detect_join_without_counting_distractor():
    from discovery.verify_round4 import teal_areas

    bounds = (229, 231, 249, 265)
    rgb = camera(synthetic(), "teal26_contrast35", dict(distractor_xy=(280, 250)))
    assert teal_areas(rgb, bounds, False) == []
    assert teal_areas(rgb, bounds, True) == [400, 180]
    rgb = rgb.copy()
    rgb[251:256, 229] = rgb[250, 229]
    assert teal_areas(rgb, bounds, True) == [585]
