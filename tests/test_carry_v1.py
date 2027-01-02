"""带液搬运技能的回归测试。只跑少量种子。"""

import json
from pathlib import Path

import pytest

from experiments.carry.v1 import freeze, order
from experiments.carry.v1.plant import Carry, Port
from experiments.carry.v1.run import EXPECT, trial
from policies.carry_v1.learned import CFG

HERE = Path(freeze.__file__).parent


def test_frozen_files_unchanged():
    freeze.check()


@pytest.mark.parametrize("case", EXPECT)
def test_expectation_holds(case):
    for seed in (7, 8, 9):
        out = trial(case, seed)
        assert out["pass"], out


def test_policy_only_sees_the_declared_port():
    assert sorted(vars(Port(Carry(1)))) == sorted(Carry.public)


def test_control_switches_are_off_in_the_official_policy():
    assert CFG["skip"] == ()


def test_loss_above_the_limit_is_never_released():
    for seed in range(40):
        assert trial("leak-edge", seed, size=1.05)["verdict"] == "stopped"


def test_arrival_scale_cannot_be_zeroed_under_the_cup():
    plant = Carry(1)
    plant.where = "to"
    assert not plant.load("to", "empty")["ok"]


def test_every_finished_cup_in_an_order_was_reweighed():
    out = order.order(5)
    assert out["closed"] and out["unweighed"] == 0
    assert not order.order(5, "leak")["closed"]


def test_record_meets_the_hard_limits():
    data = json.loads((HERE / "validation.json").read_text())
    assert data["expect"] == EXPECT
    assert data["total"]["learned"]["false_release"] == data["total"]["learned"]["damage"] == 0
