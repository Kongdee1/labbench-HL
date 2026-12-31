"""Sensor isolation, replay and acceptance checks for the P3 archive."""

from pathlib import Path
from dataclasses import replace
import json

import pytest

P3 = Path(__file__).resolve().parents[1] / "experiments/t03_precision/p3"


@pytest.fixture(autouse=True)
def modules(monkeypatch):
    for path in [P3.parent, P3.parent / "p2", P3]:
        monkeypatch.syspath_prepend(str(path))


def test_p21_pairing():
    from experiment import old, execute, scenario, TEST

    for group in (*TEST, *old.FAULTS):
        scene = scenario("regression", group, 1)
        prior = old.execute(scene, group, "guard", 200)
        paired = execute(scene, group, "p21", 200)
        assert all(paired[k] == v for k, v in prior.items())


@pytest.mark.parametrize("name", ["water", "bursts"])
def test_pixels_only_and_density(name):
    from experiment import Head, scenario, window
    from metrology import measure, density

    for i in range(10):
        s = scenario("regression", name, i)
        h = Head(s, name)
        rho = density(h.reference(), s.water)
        assert abs(rho - h.density) < 0.23
        measurements = []
        for j, ug in enumerate([0, 500000, 1000000, 2000000]):
            band = window(h.render(ug, j), s.water)
            data = h.capture(ug, j, band[0])
            value = measure(data, band, rho)
            assert value is not None and abs(value - ug) < 2500
            measurements.append(value)
        assert measurements == sorted(measurements)
        assert measure(data[:-1], band, rho) is None
        assert measure(bytes(len(data)), band, rho) is None
        assert measure(data, None, rho) is None


def test_observations_ignore_balance_bias():
    from experiment import execute, scenario
    from panel import read

    s = scenario("regression", "water", 2)
    base = []
    execute(s, "water", "p3", 200, base)
    for name, offset in [
        ("late5", 5000),
        ("late10", 10000),
        ("pulse2_5", 5000),
        ("pulse3_10", 10000),
    ]:
        frames = []
        result = execute(s, name, "p3", 200, frames)
        assert result["veto"] == "conflict" and result["active"] == 1
        assert not result["false_accept"] and not result["false_reverse"]
        k = len(frames) - 1
        assert frames[k][1:4] == base[k][1:4] and frames[k][5:7] == base[k][5:7]
        assert read(frames[k][0]) - read(base[k][0]) == offset
    assert execute(replace(s, fault="all"), "all", "p3", 200)["moves"] == 0


def test_no_fallback_to_meter():
    from experiment import execute, scenario
    from metrology import density

    assert density(bytes(76 * 60 * 3), True) is None
    for condition, veto in [
        ("blocked", "image"),
        ("occluded", "image"),
        ("missing", "calibration"),
    ]:
        result = execute(scenario("regression", condition, 0), condition, "p3", 200)
        assert result["outcome"] == "reject" and result["veto"] == veto


def test_gates_and_replays():
    from audit_p3 import load, check, summarize, TEST, FAULTS, optical

    check()
    stats = json.loads((P3 / "metrics.json").read_text())
    groups = load("test", TEST)
    assert summarize(groups, TEST) == stats["test"]
    assert optical(groups) == stats["optical"]
    assert summarize(load("faults", FAULTS), FAULTS) == stats["faults"]
    assert all(m["p3"]["lower99"] > 0.99 for m in stats["test"].values())
    for g in ("late5", "late10"):
        x = stats["faults"][g]["p3"]
        assert x["exposed"] == x["n"] == 5000
        assert x["false_accept"] == x["false_reverse"] == 0
        assert x["failed"] == {"reject": 5000}
