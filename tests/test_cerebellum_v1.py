"""小脑技能的回归测试。只跑少量种子，保证接口、判分和拦截路径不被改坏。"""

import json
from pathlib import Path

import pytest

from experiments.cerebellum.v1 import freeze
from experiments.cerebellum.v1.plants import PLANTS, Port
from experiments.cerebellum.v1.run import EXPECT, trial
from policies.cerebellum_v1 import fixed, learned

HERE = Path(__file__).resolve().parents[1] / "experiments/cerebellum/v1"


def test_frozen_files_unchanged():
    freeze.check(HERE / "freeze.json")


def test_every_group_has_a_policy_in_both_sets():
    assert set(PLANTS) == set(learned.POLICIES) == set(fixed.POLICIES)


@pytest.mark.parametrize("group", sorted(PLANTS))
def test_learned_policy_meets_expectation_on_three_seeds(group):
    for case in EXPECT[group]:
        for seed in (7, 8, 9):
            out = trial(group, case, seed, "learned")
            assert out["pass"], out


@pytest.mark.parametrize("group", sorted(PLANTS))
def test_policies_only_see_the_declared_port(group):
    plant = PLANTS[group](1)
    port = Port(plant)
    assert sorted(vars(port)) == sorted(plant.public)
    for name in ("p", "case", "truth", "rng"):
        assert not hasattr(port, name)


def test_budget_stops_a_runaway_policy():
    plant = PLANTS["rinse"](1)
    port = Port(plant)
    with pytest.raises(TimeoutError):
        for _ in range(plant.budget + 2):
            port.sense()


def test_validation_record_matches_the_expectation_table():
    data = json.loads((HERE / "validation.json").read_text())
    for cell in data["cells"]:
        assert cell["want"] == EXPECT[cell["group"]][cell["case"]]
    # 冻结验证里只剩 1 例误放行（curve/saturated，见 README 的限制一节）。
    # 这个上限是用来盯住回归的：再多一例就要先查清原因，不能顺手放宽。
    assert data["by_policy"]["learned"]["false_release"] <= 1


def test_one_whole_order_runs_end_to_end():
    """八个技能串成一张 QP1 工单，每一步都要由技能真的驱动装置。"""
    from experiments.cerebellum.v1.order import run

    out, bench = run(seed=12_345)
    assert out.status == "done", (out.status, out.reason)
    assert len(bench.runs) > 50
    assert {r["group"] for r in bench.runs} >= {"pierce", "meter", "rinse", "mix", "thermal", "seal", "curve"}


def test_a_device_fault_stops_the_order_at_that_skill():
    from experiments.cerebellum.v1.order import run

    out, _ = run(devices={"seal": "leak"}, seed=12_345)
    assert out.status == "failed"
    assert "seal" in out.reason


def test_end_to_end_record_is_complete():
    """整单里约 1% 会因为计量复核对不上而拒绝，这是安全的一侧，但不能再多。

    关键的一条是：任何一张单都不会在该停的时候报完成，所以只允许落在预期结果或
    uncertain 上。
    """
    data = json.loads((HERE / "e2e.json").read_text())
    assert data["pass"] / data["orders"] >= 0.97
    for case, cell in data["cells"].items():
        assert cell["pass"] / cell["n"] >= 0.95, (case, cell)
        assert set(cell["status"]) <= {cell["want"], "uncertain"}, (case, cell)
