"""Nominal geometry only. Independent of all task and scoring fixtures."""

import json
import numpy as np
import pytest
from experiments.arm_reach.v1.kinematics import (
    CELL,
    DOWN,
    SIDE,
    forward,
    inverse,
    HERE,
    TOOL,
    SPEC,
    LENGTH,
)
from experiments.arm_reach.v1.run import report, route, screen, gantry


@pytest.mark.parametrize(
    "tip,rotation",
    [([-800, 600, 12], DOWN), ([0, 850, 240], SIDE), ([800, 600, 380], DOWN)],
)
def test_reverse_all_solutions(tip, rotation):
    solutions = list(inverse(tip, rotation))
    assert solutions
    for q in solutions:
        points, R = forward(q)
        np.testing.assert_allclose(points[-1], tip, atol=1e-7)
        np.testing.assert_allclose(R, rotation, atol=1e-9)
        assert np.all(abs(np.degrees(q)) <= SPEC["joint_limit_abs_deg"])


def test_branch_gap_and_impossible_targets():
    assert not list(inverse([0, 0, 150], DOWN))
    assert not list(inverse([2000, 600, 12], DOWN))
    with pytest.raises(ValueError):
        list(inverse([np.nan, 0, 0], DOWN))
    with pytest.raises(ValueError):
        list(inverse([0, 600, 12], -np.eye(3)))
    with pytest.raises(ValueError):
        screen([], DOWN)
    with pytest.raises(ValueError):
        list(route(dict(pitch_mm=1700, rail_half_mm=1600, high=False)))


def test_gantry_local_and_rail_clear():
    assert gantry([("a", [-150, 0, 12, 0]), ("b", [150, 0, 160, 0])])["within_travel"]
    path = list(route(CELL["cases"]["slide"]))
    for (_, a), (phase, b) in zip(path, path[1:]):
        if phase == "slide":
            assert a[2] == b[2] == 160 and a[0] - a[3] == b[0] - b[3]
        else:
            assert a[3] == b[3]
    assert (
        LENGTH == TOOL["length_mm"] + TOOL["size_mm"][2] + CELL["design"]["adapter_mm"]
    )


def test_registered_cases():
    frames = {}
    r = report(frames)
    assert {k: v["arm"]["status"] for k, v in r["cases"].items()} == dict(
        near="sampled",
        blocked="tool_obstacle",
        raised="sampled",
        wide="no_pose",
        slide="sampled",
    )
    assert all(not v["gantry"]["within_travel"] for v in r["cases"].values())
    assert r["side"]["status"] == "sampled"
    for name in ("near", "slide", "raised"):
        assert len(frames[name]) == r["cases"][name]["arm"]["samples"]
        assert (
            frames[name][0] == frames[name][-1]
            or frames[name][0][1] == frames[name][-1][1]
        )
    assert not frames["wide"]
    assert len(frames["blocked"]) == r["cases"]["blocked"]["arm"]["sample"]
    stored = json.loads((HERE / "checks.json").read_text())
    for key in ("cases", "side", "sha256", "tool_length_mm", "moving_load_g"):
        assert r[key] == stored[key]
