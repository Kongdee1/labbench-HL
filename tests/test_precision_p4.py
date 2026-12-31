"""Paired baseline, isolation, motion limits and calibration regression tests."""

import json
from pathlib import Path
import pytest

HERE = Path(__file__).resolve().parents[1] / "experiments/t03_precision/p4"


@pytest.fixture(autouse=True)
def modules(monkeypatch):
    for p in (HERE.parent, HERE.parent / "p2", HERE.parent / "p3", HERE):
        monkeypatch.syspath_prepend(str(p))


def test_p3_unchanged_for_shared_scenarios():
    from run_p4 import p3, execute, scenario, chosen

    for g in (*p3.TEST, *p3.FAULTS):
        s = scenario("regression", g, 5)
        old = p3.execute(s, g, "p3", 200)
        paired = execute(s, g, "p3", 200, chosen())
        assert all(paired[k] == v for k, v in old.items())


def test_two_references_are_independent_and_fail_closed():
    from run_p4 import Station, scenario, execute, chosen
    from dual import standard_b
    from metrology import density

    for group in ("water", "bursts"):
        scene = scenario("regression", group, 0)
        st = Station(scene, group)
        a, b = density(st.a, scene.water), standard_b(st.b, scene.water)
        assert abs(a - b) < 0.5
        assert st.a != st.b
        miscal = Station(scene, "miscal")
        assert miscal.b == st.b and miscal.a != st.a
        bad_b = Station(scene, "bad_b")
        assert bad_b.a == st.a and bad_b.b != st.b
        for g, veto in [
            ("combined", "disagree"),
            ("bad_b", "disagree"),
            ("lost_b", "calibration"),
            ("missing", "calibration"),
        ]:
            r = execute(scene, g, "p4", 200, chosen())
            assert r["veto"] == veto and not r["moves"] and not r["active"]
            assert r["outcome"] == "reject" and not r["false_reverse"]
    assert standard_b(bytes(76 * 60 * 3), True) is None


def test_online_drift_has_already_reached_the_working_balance():
    from run_p4 import scenario, execute, chosen
    from panel import read

    s = scenario("regression", "water", 0)
    clean, bad = [], []
    execute(s, "water", "p4", 200, chosen(), clean)
    r = execute(s, "online", "p4", 200, chosen(), bad)
    assert r["active"] and r["moves"] == 1 and r["veto"] == "disagree"
    assert not r["ok"] and not r["false_accept"] and not r["false_reverse"]
    assert bad[:-1] == clean[: len(bad) - 1]
    x, y = bad[-1], clean[len(bad) - 1]
    assert x[1:3] == y[1:3] and x[4] == y[4] and x[3] != y[3]
    # The panel may still be settling. Check the injected difference once stable.
    from run_p4 import Fixture
    from dataclasses import replace

    pair = [Fixture(s), Fixture(replace(s, biases=tuple(v + 5000 for v in s.biases)))]
    for env in pair:
        env.advance(0)
        env.advance(300000)
        while not env.stable:
            env.advance(0)
    assert read(pair[1].frame()) - read(pair[0].frame()) == 5000


def test_estimator_symmetry_and_integrity():
    from run_p4 import scenario, Station, chosen
    from dual import profile, centreline, X
    import numpy as np

    y = 100 + 5 * X - 10 * X**2
    assert centreline(y, chosen()) == pytest.approx(y.mean())
    station = Station(scenario("regression", "correlated_beads", 3), "correlated_beads")
    _, band, strip = station.snapshot(1000000, 2)
    m, fit = profile(strip, band, 800, chosen())
    assert fit and m > 0
    mirrored = np.frombuffer(strip, np.uint8).reshape(224, 896)[:, ::-1].tobytes()
    assert profile(mirrored, band, 800, chosen()) == (m, True)
    assert profile(bytes(len(strip)), band, 800, chosen()) == (None, False)


def test_archive_and_predefined_gates():
    from audit_p4 import load, check, TEST, FAULTS, summarize

    check()
    report = json.loads((HERE / "metrics.json").read_text())
    for name, groups in (("test", TEST), ("faults", FAULTS)):
        assert summarize(load(name, groups), groups) == report[name]
    for g in TEST:
        assert report["test"][g]["p4"]["lower99"] > 0.99
    faults = report["faults"]
    for g in ("combined", "online"):
        r = faults[g]["p4"]
        assert r["false_accept"] == r["false_reverse"] == 0
        assert r["exposed"] == (5000 if g == "online" else 0)
        assert r["failed"] == {"reject": 5000}
    group = faults["correlated_beads"]
    assert group["p4"]["veto"].get("conflict", 0) < min(
        50, group["p3"]["veto"]["conflict"]
    )


def test_primary_confirmation_on_old_failure():
    from run_p4 import check, scenario, chosen, execute
    import verify

    s = scenario(check()["root"], "shift", 1063)
    old = execute(s, "shift", "p4", 200, chosen())
    new = verify.execute(s, "shift", "p41", 200, chosen())
    assert old["false_accept"] and old["flags"] == "unconfirmed"
    assert new["veto"] == "primary" and not new["false_accept"]


def test_primary_from_panel_and_tail_fallback():
    import verify
    from adaptive import primary, profile
    from metrology import measure
    from plant import display
    import numpy as np

    for pose in [(2, 1, 255), (12, 8, 155)]:
        for v in [0, 1100, 500000, 501100, 2000000]:
            frame = display((v, v + 200, v + 300), True, True, pose).tobytes()
            assert primary(frame) == v
    s = verify.scenario("regression", "correlated_beads", 9)
    station = verify.Station(s, "correlated_beads")
    _, band, strip = station.snapshot(1000000, 2)
    pixels = np.frombuffer(strip, np.uint8).reshape(224, 896).copy()
    pixels[10:180, :48] = station.head.dark
    raw = pixels.tobytes()
    m, correlated = profile(raw, band, 800, 128)
    assert correlated and m == measure(raw, band, 800)


def test_confirmation_archive_integrity():
    import verify
    from audit_p4 import confirmation_rows, details

    verify.check()
    report = json.loads((HERE / "validation-metrics.json").read_text())
    for name, (groups, arms) in verify.PHASES.items():
        data = confirmation_rows(name)
        for g in groups:
            subset = [r for r in data if r["group"] == g]
            for i, a in enumerate(arms):
                assert details(subset[i :: len(arms)]) == report[name][g][a]
    for g in verify.TEST:
        assert report["test"][g]["p41"]["lower99"] > 0.99
    for g in ("combined", "online", "late5", "late10", "corr5", "corr10"):
        m = report["faults"][g]["p41"]
        assert m["false_accept"] == m["false_reverse"] == 0
        assert m["failed"] == {"reject": m["n"]}
        assert m["exposed"] == (0 if g == "combined" else m["n"])
    assert report["faults"]["correlated_beads"]["p41"]["veto"].get("conflict", 0) < 50
