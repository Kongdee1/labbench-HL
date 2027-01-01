import random

import pytest

from experiments.chemistry.ch1.baseline import Stop, titrate
from experiments.chemistry.ch1.order import FAULTS, run
from experiments.chemistry.ch1.plant import Cup, equilibrium_ph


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
