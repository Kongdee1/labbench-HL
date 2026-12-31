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
