import csv
import hashlib
import json
from collections import Counter
from math import exp

import pytest

from experiments.contact.v6.contact import (
    HERE,
    CFG,
    DATA,
    Cap,
    OPEN_Z,
    U,
    sample,
    relax,
)
from experiments.contact.v6.run import AXES, CORNERS, ANGLES, static_test, opening


def test_drawing_estimates_and_lateral_miss():
    for spec in DATA["drawings"].values():
        scale = DATA["drawing_estimates"]["points_per_mm"]
        assert (spec["hook_bottom_pt"] - spec["top_pt"]) / scale == pytest.approx(
            3.92, abs=0.02
        )
        assert (spec["x_center_pt"] - spec["outer_pt"]) / scale == pytest.approx(
            9.7, abs=0.02
        )
    assert abs(sample((0, U, OPEN_Z), 0)[4]) < 1.0e-9
    assert sample((-8, U, OPEN_Z + 0.2), 0)[0] == 0


def test_same_static_offsets_find_contact_without_changing_the_geometry_score():
    cases = [(a, c, o) for a in ANGLES for c in (False, True) for o in AXES]
    old = Counter(
        static_test(*args, False, 0, True)["original_geometry"] for args in cases
    )
    assert old == {"separated": 16, "penetrating": 16, "tangent": 28}
    for off in AXES + CORNERS:
        for angle in ANGLES:
            for closing in (False, True):
                row = static_test(angle, closing, off, True, CFG["seed"])
                assert row["status"] == "seated" and row["guard_mm"] > 0
                assert row["original_geometry"] == "penetrating"


def test_free_response_and_latch():
    assert relax(110, 75, 0.25, 0.25) == pytest.approx(75 + 35 / exp(1))
    assert relax(110, 125, 1, 1) > 110
    cap = Cap(13, 75, 0.25)
    cap.step((0, U, OPEN_Z + 0.05), 0.005)
    assert cap.latched and cap.free_angle(1) == 0
    cap.step((0, U, OPEN_Z + 0.32), 0.005)
    assert not cap.latched and cap.angle > 0


def test_recovery_and_force_stop():
    good = opening((0.5, 0.5, 0.5), 28, 75, 0.25, "register", 61703)
    assert good["reached"] and good["guard_mm"] > 0
    assert good["angle_1s_deg"] < 90 < good["held_deg"]
    assert good["unloaded_frames"] > 0
    stopped = opening((0.5, 0.5, 0.5), 35, 75, 0.25, "register", 61703)
    assert stopped["stop"] == "load_stop" and not stopped["reached"]
    assert stopped["held_deg"] is None


def test_published_results_are_paired_and_sources_match():
    report = json.loads((HERE / "review.json").read_text())
    for path, expected in report["inputs"].items():
        assert hashlib.sha256((HERE / path).read_bytes()).hexdigest() == expected
    with (HERE / "opening.csv").open() as f:
        rows = list(csv.DictReader(f))
    scenarios = None
    for mode, summary in report["dynamic"].items():
        group = [r for r in rows if r["mode"] == mode]
        keys = {(r["offset"], r["release_N"], r["rest_deg"], r["tau_s"]) for r in group}
        assert len(keys) == len(group) == 420
        assert scenarios is None or keys == scenarios
        scenarios = keys
        assert Counter(r["stop"] for r in group) == summary["stop"]
        assert sum(r["reached"] == "True" for r in group) == summary["reached"]
