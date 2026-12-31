"""Isolated regression cases using synthetic images only."""

import sys

import numpy as np
import pytest

from benchmark.isolation import isolated
from discovery.propose_stripe import propose
from discovery.run import EXPANDED, R2_SHA256, SEEDS, candidate
from labbench.api import Sensors

mac = pytest.mark.skipif(sys.platform != "darwin", reason="macOS sandbox required")


def pickup(rgb, support=55):
    policy = candidate(26, 10, support_pct=support)
    with isolated(policy) as act:
        return act(Sensors(0.30, (0.0,) * 5, (0.0,) * 5, rgb))


def sample(slope, votes=20, gap=4):
    image = np.zeros((480, 640, 3), np.uint8)
    for i in range(20):
        x = 230 + i
        y = 250 + slope * (i // 3)
        image[231:y, x] = (10, 160, 170)
        if i < votes:
            image[y : y + gap, x] = 235
        image[y + gap : 272, x] = (10, 160, 170)
    return image


@mac
@pytest.mark.parametrize("slope", [-1, 0, 1])
def test_white_band_merge_even_with_overlapping_boxes(slope):
    full = sample(slope)
    full[231:272, 230:250] = (10, 160, 170)
    expected = pickup(full)
    assert expected.x < 0
    assert pickup(sample(slope)) == expected
    assert pickup(sample(slope, 0)) != expected
    assert pickup(sample(slope, gap=11)) != expected


@mac
def test_vote_boundary_and_strict_mode():
    merged = pickup(sample(1))
    assert pickup(sample(1, 11)) == merged
    assert pickup(sample(1, 10)) != merged
    assert pickup(sample(1, 11), 85) != merged
    assert pickup(sample(1, 17), 85) == merged


def test_paired_seeds_hash_and_search_feedback():
    assert candidate(26, 10).sha256 == R2_SHA256
    assert EXPANDED == SEEDS + tuple(range(33, 42))
    history = [([26, 55], [9]), ([26, 85], [10])]
    assert propose(history) == [23, 85]
    assert propose(history + [([23, 85], [10])]) == [29, 85]
    assert propose(history + [([23, 85], [11])]) == [20, 85]
    with pytest.raises(ValueError):
        candidate(26, 10, support_pct=10)


def test_diagnostic_recognizes_overlapping_boxes_and_local_gap():
    from experiments.t01_dev.stripe_check import inspect_rgb

    assert inspect_rgb(sample(1)) == (-2, 20, 20)
    assert inspect_rgb(sample(-1, 11)) == (-2, 11, 20)
    assert inspect_rgb(sample(0)) == (4, 20, 20)
    assert inspect_rgb(np.zeros((480, 640, 3), np.uint8)) == (None, None, None)


def test_missing_or_substituted_comparison_fails(tmp_path):
    import json

    from benchmark.t01 import VERSION
    from discovery.verify import verify

    report = tmp_path / "report.json"
    record = dict(
        version=VERSION, round_id=3, track="development/sensors", iterations=[{}] * 4
    )
    report.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="incomplete"):
        verify(tmp_path, report)
    record["comparison"] = dict(sha256="wrong")
    report.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="comparison"):
        verify(tmp_path, report)
