"""Regression coverage for the optical veto and the empty-cup check."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

P2 = Path(__file__).resolve().parents[1] / "experiments/t03_precision/p2"


@pytest.fixture(autouse=True)
def local_modules(monkeypatch):
    monkeypatch.syspath_prepend(str(P2.parent))
    monkeypatch.syspath_prepend(str(P2))


@pytest.mark.parametrize("water,limit", [(True, 14000), (False, 45000)])
def test_fiducial_mass_and_occlusion(water, limit):
    from optics import Camera
    from vision import estimate

    for seed in range(12):
        camera = Camera(seed, water)
        masses = [0, 500000, 1000000, 2000000]
        readings = [estimate(camera.render(m, 1), water) for m in masses]
        assert sorted(readings) == readings
        assert all(abs(m - r) < limit for m, r in zip(masses, readings, strict=True))
        blocked = Camera(seed, water, "occluded").render(500000, 1)
        assert estimate(blocked, water) is None


def test_reject_missing_camera_and_allow_wait():
    from study import case, Controller, Fixture

    s = case("dev", "water", 1)
    env = Fixture(s)
    for bad in (None, b"", bytes(96 * 240 * 3)):
        agent = Controller(s.target, True, 200)
        assert agent.step(env.frame(), bad) == "reject"
        assert agent.veto == "image"
    env.stable = False
    assert Controller(s.target, True, 200).step(env.frame(), None) == 0


def test_independent_side_camera():
    from study import case, execute
    from panel import read

    scene = case("dev", "water", 11)
    base, faulty = [], []
    execute(scene, "water", "vision", 200, base)
    bad = execute(replace(scene, fault="all"), "all", "vision", 200, faulty)
    k = len(faulty) - 1
    assert base[k][1] == faulty[k][1] and base[k][3] == faulty[k][3]
    assert read(faulty[k][0]) - read(base[k][0]) == 120000
    assert bad["veto"] == "conflict" and bad["outcome"] == "reject"
    assert bad["waste"] == 0


def test_original_scoring_and_unchanged_vision_control():
    from study import case, execute, a4, GROUPS, FAULTS
    from plant import trial
    from followup import execute as follow

    for g in (*GROUPS, *FAULTS):
        s = case("dev", g, 5)
        original = trial(s, a4.control)
        paired = execute(s, g, "a4", 200)
        assert all(paired[k] == v for k, v in original.items())
        assert follow(s, g, "vision", 200) == execute(s, g, "vision", 200)


def test_zero_and_late_faults_use_different_sensors():
    from followup import execute, case

    for g, veto in [
        ("bias5", "zero"),
        ("all", "zero"),
        ("late120", "conflict"),
        ("occluded", "image"),
    ]:
        frames = []
        r = execute(case("dev", g, 7), g, "guard", 200, frames)
        assert r["veto"] == veto and not r["false_accept"] and not r["false_reverse"]
        assert (r["moves"] == 0) == (veto == "zero")
        assert frames[0][2] == 0 and frames[1][6] == pytest.approx(1.45)


def test_freezes_and_archived_results():
    from study import frozen, TEST, FAULT
    from review import load, summarize, zero

    assert frozen()["reserve"] == 200
    assert zero.hashes() == json.loads((P2 / "zero-freeze.json").read_text())["hashes"]
    for extra, arm, groups in [(False, "vision", FAULT), (True, "guard", zero.FAULTS)]:
        prefix = "zero-" if extra else ""
        report = json.loads((P2 / (prefix + "metrics.json")).read_text())
        for name, sizes in [("test", TEST), ("faults", groups)]:
            assert summarize(load(name, sizes, extra), sizes) == report[name]
        assert report["test"]["bursts"][arm]["lower99"] > 0.99
        for g in ["all", "late120", "bias5"] if extra else ["all"]:
            check = report["faults"][g][arm]
            assert check["false_accept"] == check["false_reverse"] == 0
            assert check["failed"] == {"reject": groups[g]}
