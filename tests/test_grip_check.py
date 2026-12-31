from experiments.grip_check.run import checks, counts, held, load_n
from labbench.api import Sensors


def test_checks_are_paired_and_observe_thresholds():
    assert checks(22, 0.5) == (False, False)
    assert checks(22.1, 0.099) == (True, False)
    assert checks(22.1, 0.1) == (True, True)


def test_probe_uses_last_five_samples_relative_to_empty():
    def obs(z):
        return Sensors(0, (), (0, 0, z, 0, 0), None)

    assert load_n([obs(1)] * 5, [obs(40)] + [obs(1.25)] * 5) == 0.25


def test_ground_truth_requires_two_contacts_clear_of_deck():
    pads = {"left_pad", "right_pad"}
    assert held(50, pads)
    assert not held(49, pads)
    assert not held(55, pads | {"table"})
    assert not held(55, {"left_pad"})


def test_confusion_matrix_order():
    rows = [{"pass_a": 1, "held": 0}] * 2 + [{"pass_a": 0, "held": 1}]
    assert counts(rows, "pass_a") == [2, 1, 0, 0]
