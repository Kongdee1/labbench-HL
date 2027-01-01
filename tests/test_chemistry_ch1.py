import random

import pytest

from experiments.chemistry.ch1.adaptive import HeuristicV2, fit_endpoint
from experiments.chemistry.ch1.baseline import Stop, titrate
from experiments.chemistry.ch1.careful import careful, response_time, run_replicated
from experiments.chemistry.ch1.check_v4 import METHODS
from experiments.chemistry.ch1.compare import RULES
from experiments.chemistry.ch1.order import FAULTS, run
from experiments.chemistry.ch1.plant import Cup, equilibrium_ph
from experiments.chemistry.ch1.quick import quick_step_test
from experiments.chemistry.ch1.stress import V2


def test_known_equilibria():
    # 0.05 M acetic acid alone; half neutralised (pH = pKa); equivalence point.
    assert equilibrium_ph("acetic", 2.5, 0, 0, 50) == pytest.approx(3.03, abs=0.02)
    assert equilibrium_ph("acetic", 2.5, 1.25, 0, 50) == pytest.approx(4.76, abs=0.02)
    assert equilibrium_ph("acetic", 2.5, 2.5, 0, 50) == pytest.approx(8.73, abs=0.02)


def test_mass_is_conserved_after_drops_fall():
    cup = Cup(random.Random(1), "acetic", 0.5, 0.1)
    for _ in range(20):
        cup.dose(0.1)
    cup.wait(120)
    cup.wait(120)
    assert cup._delivered == pytest.approx(cup._lost, abs=1e-6)
    assert cup._base + cup._unmixed == pytest.approx(cup._lost * 0.1, abs=1e-6)


def test_order_is_reproducible():
    assert run(3) == run(3)


@pytest.mark.parametrize("fault", FAULTS)
def test_faults_never_release_a_value(fault):
    for seed in range(3):
        result = run(seed, fault=fault)
        assert result["status"] == "uncertain"
        assert result["value_molar"] is None


def test_endpoint_matches_stoichiometry():
    grams, _, _ = titrate(Cup(random.Random(4), "acetic", 0.5, 0.1), 5.0, 0.02)
    assert grams == pytest.approx(5.0 * 1.004, rel=0.01)


def test_invalid_actions_are_rejected():
    cup = Cup(random.Random(1), "acetic", 0.5, 0.1)
    with pytest.raises(ValueError):
        cup.dose(0)
    with pytest.raises(ValueError):
        cup.wait(-1)
    with pytest.raises(ValueError):
        run(1, fault="typo")


def test_dose_limit_stops():
    with pytest.raises(Stop, match="dose_limit"):
        titrate(Cup(random.Random(1), "acetic", 0.5, 0.1), 5.0, 0.02, limit=3)


def test_fit_recovers_endpoint_with_probe_offset():
    curve = []
    for grams in (4.9, 4.95, 4.98, 5.0, 5.02, 5.05, 5.1):
        ph = equilibrium_ph("acetic", 0.5, grams * 0.1, 0, 50 + grams)
        curve.append((grams, ph + 0.1))
    assert fit_endpoint(curve) == pytest.approx(5.0, abs=0.003)


def test_fit_refuses_an_unbracketed_curve():
    with pytest.raises(Stop, match="endpoint_not_bracketed"):
        fit_endpoint([(4.9, 6.5), (5.1, 10.5)])


@pytest.mark.parametrize("name", ["pid_fast", "pid_precise", "heuristic"])
def test_adaptive_rules_need_fewer_additions(name):
    new, old = run(1, method=RULES[name]), run(1)
    assert new["correct"] and old["correct"]
    assert new["doses"] < old["doses"] / 2


@pytest.mark.parametrize("fault", FAULTS)
def test_adaptive_rule_stops_on_faults(fault):
    assert run(1, fault=fault, method=RULES["heuristic"])["status"] == "uncertain"


def test_v2_fixes_the_recorded_v1_halt():
    assert run(273410716, method=RULES["heuristic"])["reason"] == "curve_too_short"
    assert run(273410716, method=V2["heuristic_v2"])["correct"]


def test_extra_acid_adds_to_titratable_total():
    plain = equilibrium_ph("acetic", 0.5, 0.5, 0, 55)
    assert equilibrium_ph("acetic", 0.35, 0.5, 0, 55, ((0.15, 1.75e-5),)) == pytest.approx(plain)


@pytest.mark.parametrize("lag", [1.0, 4.0])
def test_response_time_is_recovered(lag):
    for seed in range(5):
        cup = Cup(random.Random(seed), "acetic", 0.5, 0.1, probe_lag=lag)
        assert response_time(cup.step_test()) == pytest.approx(cup._tau_probe, rel=0.1)


def test_slow_probe_is_refused():
    cup = Cup(random.Random(1), "acetic", 0.5, 0.1, probe_lag=20.0)
    with pytest.raises(Stop, match="probe_too_slow"):
        careful(HeuristicV2)(cup, 5.0, 0.02)


def test_replicated_order_corrects_acid_water_only_with_a_blank():
    method = careful(HeuristicV2)
    assert run_replicated(1000, method, water_acid_mmol=0.01)["correct"]
    ignored = run_replicated(1000, method, water_acid_mmol=0.01, subtract_blank=False)
    assert ignored["reason"] == "control_failed"


def test_v4_fixes_the_recorded_v3_halt():
    assert run(1525134744, method=METHODS["v3"])["reason"] == "curve_too_short"
    assert run(1525134744, method=METHODS["v4"])["correct"]


def test_quick_step_test_falls_back_for_a_slow_probe():
    fast = Cup(random.Random(2), "acetic", 0.5, 0.1)
    slow = Cup(random.Random(2), "acetic", 0.5, 0.1, probe_lag=6.0)
    assert quick_step_test(fast) == pytest.approx(fast._tau_probe, rel=0.1)
    assert fast._clock == 40
    assert quick_step_test(slow) == pytest.approx(slow._tau_probe, rel=0.1)
    assert slow._clock == 160
