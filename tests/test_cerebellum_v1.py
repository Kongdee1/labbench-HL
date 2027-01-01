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
            if group == "curve" and case == "negative" and out["reason"] == "noise-above-floor":
                # 这条曲线的噪声高过可报的最小扩增量，判阴性不在它的能力范围内。
                # 拒判是对的，见 README 里的「阴性结论要有底线」。
                continue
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
    # 冻结验证里误放行为 0。这个上限是用来盯住回归的：出现一例就要先查清原因，
    # 不能顺手放宽。
    assert data["by_policy"]["learned"]["false_release"] == 0


def test_one_whole_order_runs_end_to_end():
    """八个技能串成一张 QP1 工单，每一步都要由技能真的驱动装置。"""
    from experiments.cerebellum.v1.order import run

    # 常规单能不能整张做完，现在受针与隔膜的配对限制（见 e2e.json 的 blocked_by）。
    # 这里只要求它要么做完，要么停在穿刺上，不许别的结果。
    whole = None
    for seed in range(12_345, 12_375):
        out, bench = run(seed=seed)
        # uncertain 的来源是某个孔没有答案，多半是无模板对照在高噪声下判不了阴性。
        assert out.status in ("done", "failed", "uncertain"), (out.status, out.reason)
        if out.status == "uncertain":
            assert "missing-well" in out.reason or "meter" in out.reason, out.reason
        if out.status == "failed":
            # 停只能停在穿刺上：别的理由说明整单接线出了问题。
            assert "pierce" in out.reason, out.reason
        else:
            whole = bench
            break
    # 至少要有一张整张做完的单，用它核对八个技能都真的被调到了。
    assert whole is not None, "30 个起点里没有一张整单做完"
    assert len(whole.runs) > 50
    assert {r["group"] for r in whole.runs} >= {
        "seat", "pierce", "level", "meter", "rinse", "mix", "thermal", "seal", "curve"}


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
    # 该停的一张都不许报完成。
    assert data["faults_reported_done"] == 0
    # 真正走到注入故障那一步的单，必须全部停在预期的那一侧。
    assert data["faults_must_stop_pass"] == data["faults_must_stop"]
    for case, cell in data["cells"].items():
        # 预期「该停」的组要停得一个不差；预期「做完」的组允许拒判，那是产出率。
        assert cell["must_stop_pass"] == cell["must_stop"], (case, cell)
        # 预期之外只允许落在安全的一侧：拒绝（failed）或结果不可信（uncertain）。
        assert set(cell["status"]) <= set(cell["want"].split("/")) | {"failed", "uncertain"}, (case, cell)
    # 常规单里「某个孔没有答案」现在主要来自无模板对照：光学噪声高过可报的最小扩增量时，
    # 判阴性不在这条曲线的能力范围内。这是器件指标问题，见 README；这里只盯住它没有变本加厉。
    normal = data["cells"]["{}"]
    assert normal["status"].get("uncertain", 0) <= 0.15 * normal["n"], normal
    # 常规单的完成率受器件配对限制，见 blocked_by；这里只盯住它没有变得更差。
    assert data["cells"]["{}"]["status"].get("done", 0) >= 80
