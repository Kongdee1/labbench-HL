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
    # 同一台台架现在测四个量，所以重跑范围是三个技能：穿刺、撬盖、压盖。
    assert retrain_scope()["skills_to_retrain"] == ["lid", "pierce", "press"]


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


def test_the_drive_limit_window_needs_room_between_latching_and_crushing():
    """驱动的力限要落在「扣得上」和「压得坏」之间，放不下余量就该说放不下。

    这是 press.crush_n 排第一个测的理由：力限按它定，它估错就等于没有上界。
    """
    from experiments.rig.septum_force.analyze import press_verdicts

    wide = press_verdicts([8, 10, 12, 14, 18], [55, 58, 60, 62, 65])
    assert wide["has_margin"]
    lo, hi = wide["drive_limit_window_n"]
    assert lo < hi
    # 扣合力逼近压坏力时，没有力限能同时满足两头——这不是调参能解决的。
    tight = press_verdicts([30, 33, 36], [55, 58, 60])
    assert not tight["has_margin"]
    assert tight["drive_limit_window_n"] is None


def test_a_lid_pressed_without_a_snap_is_not_reported_as_latched():
    """力升到顶不回落，说明盖子是被压住的，不是扣上的，不能报成扣合。"""
    from experiments.rig.septum_force.analyze import press_curve

    rows = [(i * 0.01, 0.0, 0.01 * i) for i in range(200)] + [(2.0 + i * 0.01, 0.0, 2.0)
                                                              for i in range(50)]
    out = press_curve(rows)
    assert out["ok"] and out["latched"] is False, out
