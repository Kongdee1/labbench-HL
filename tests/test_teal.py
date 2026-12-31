"""Archived RGB and synthetic clutter only. No simulator or pose access."""

import sys

import numpy as np
import pytest
from PIL import Image

from benchmark.isolation import isolated
from discovery.propose_teal import propose
from discovery.run import ROOT, candidate
from labbench.api import Action, Sensors

mac = pytest.mark.skipif(sys.platform != "darwin", reason="macOS sandbox required")


def test_paired_ablation_then_follow_feedback():
    assert propose([]) == [20, 10]
    history = [([20, 10], [1])]
    assert propose(history) == [20, 0]
    history.append(([20, 0], [2]))
    assert propose(history) == [26, 0]
    assert propose(history + [([26, 0], [3])]) == [29, 0]
    assert propose(history + [([26, 0], [1])]) == [14, 0]
    assert propose([([20, 10], [1]), ([20, 0], [1])]) == [26, 10]


def observe(rgb, tick=15):
    return Sensors(tick * 0.02, (0.0,) * 5, (0.0,) * 5, rgb)


@mac
def test_archived_rgb_preserves_bottle_and_excludes_trim():
    rgb = np.array(Image.open(ROOT / "assets/t01.png").convert("RGB"))
    with isolated(candidate(20)) as first, isolated(candidate(20, 10)) as second:
        assert first(observe(rgb)) == second(observe(rgb)) != Action()
        old = first(observe(rgb, 445))
        new = second(observe(rgb, 445))
        assert new.x < old.x < 0 and new.y > old.y > 0


@mac
def test_merge_aligned_stripe_only_and_ignore_border_noise():
    rgb = np.zeros((480, 640, 3), np.uint8)
    teal = (10, 150, 160)
    rgb[210:250, 280:320] = teal  # larger, cut by supply boundary
    rgb[100:105, 120:165] = teal  # thin strip
    rgb[305, 250] = teal

    def pickup(gap=10):
        with isolated(candidate(20, gap)) as act:
            return act(observe(rgb))

    assert pickup() == Action()
    rgb[230:250, 230:250] = teal
    core = pickup()
    assert core.x < 0
    rgb[261:268, 230:250] = teal  # too far away
    rgb[255:262, 210:224] = teal  # not aligned
    assert pickup() == core
    rgb[255:261, 230:250] = teal
    assert pickup(0) == core
    assert 0 < pickup().y < core.y


@pytest.mark.parametrize("start", [None, 15, 445])
def test_post_search_audit_distinguishes_missing_block_and_skipped_vial(start):
    from experiments.t01_dev.audit import block_error_mm

    actions = [dict(x=0, y=0)] * 1000
    if start is not None:
        actions[start] = dict(x=-0.122, y=0.062)
        actions[start + 220] = dict(x=0.17, y=0.075)
    frame = {"objects": {"block": {"pose": {"xyz_m": [-0.123, 0.064, 0.025]}}}}
    trace = {"actions": actions, "frames": [frame] * 16}
    expected = (None, None) if start is None else (1.0, -2.0)
    assert block_error_mm(trace) == expected
