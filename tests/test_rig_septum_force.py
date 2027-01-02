"""台架分析脚本的测试：流程能跑，而且读不出来的曲线要说读不出来，不能硬给一个数。"""

import math
import random

from experiments.rig.septum_force.analyze import (DROP_SIGMA, demo, library_values, one_curve,
                                                  retrain_scope, summarize, verdicts)


def test_demo_pipeline_gives_library_values_and_scope():
    summary = summarize(demo())
    assert summary["baseline"]["readable_share"] == 1.0
    out = verdicts(summary)
    assert out["ready"] and out["breakthrough_is_readable"]
    values = library_values(summary)
    lo, hi = values["septum.puncture_force_n"]["range"]
    assert 0 < lo < hi
    assert values["septum.puncture_force_n"]["source"] == "measured"
    # 撬盖借的是同一套驱动的力上限（needle.axial_force_limit_n），所以实测改了那个数，
    # 要重跑的不只有穿刺。这是登记了撬盖技能之后才出现的连带范围。
    assert retrain_scope()["skills_to_retrain"] == ["lid", "pierce"]


def test_a_curve_without_a_breakthrough_is_reported_unusable():
    """机台太软或膜太软时突降会被抹平。那种曲线要判成读不出来，而不是给一个峰值了事。"""
    rng = random.Random(3)
    rows, t, z = [], 0.0, 0.0
    for _ in range(200):
        rows.append((t, 0.0, rng.gauss(0.0, 0.05)))
        t += 0.01
    while z < 3.0:                      # 一路单调上升，没有任何跌落
        z += 0.01
        rows.append((t, z, 3.0 * z + rng.gauss(0.0, 0.0005)))
        t += 0.1
    out = one_curve(rows)
    assert not out["ok"] and out["why"] in ("no-drop", "no-clear-drop", "no-contact"), out


def test_a_flat_or_dead_channel_is_not_summarized():
    rows = [(i * 0.01, 0.0, 1.0) for i in range(300)]
    assert one_curve(rows)["why"] == "flat-baseline"
    assert verdicts(summarize({"baseline": [one_curve(rows)]}))["ready"] is False


def test_drop_must_clear_the_noise_by_the_declared_factor():
    """突降判据用的倍数要和文档里写的一致，改了要有人看见。"""
    assert DROP_SIGMA == 5.0
    assert math.isclose(DROP_SIGMA, 5.0)
