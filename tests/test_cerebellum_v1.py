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


def test_amplitude_ladders_never_release_a_wrong_result():
    """幅度梯度的约束只有一条：没有任何一档放行错的结果，也没有任何一档撞硬限。"""
    data = json.loads((HERE / "limits.json").read_text())
    assert len(data["ladders"]) == 7
    for row in data["ladders"]:
        assert row["first_leak"] is None, row["name"]
        assert row["damage"] == 0, row["name"]
        for step in row["steps"]:
            assert step["false-release"] == 0, (row["name"], step["value"])
            total = step["correct"] + step["stopped"] + step["damage"]
            assert total == data["per_rung"], (row["name"], step["value"])


def test_seat_must_release_before_it_confirms():
    """落座那三条要求不是口号：按错误顺序写的同样认真的策略会放行错的结果。

    早先在 0.02 mm 的判据下，这两份对照还分得出高下（夹着抖伤产出率、夹着确认放行错结果）。
    判据改成由穿刺对中公差分摊来的 0.43 mm 之后，两者的漏数就差不多了，所以那条更细的
    结论只对当时的判据成立，这里不再断言它。留下的是硬的那条：两份都漏，正式策略不漏。
    """
    from experiments.cerebellum.v1 import wrong_order
    from experiments.cerebellum.v1.library_params import params
    from experiments.cerebellum.v1.plants import PLANTS, Port
    from policies.cerebellum_v1.learned import POLICIES

    table = params()
    leaks = {}
    for name, policy in (("dither-while-gripped", wrong_order.seat_dither_while_gripped),
                         ("confirm-while-gripped", wrong_order.seat_confirm_while_gripped),
                         ("official", POLICIES["seat"])):
        bad = 0
        for case in PLANTS["seat"].cases:
            for seed in range(41_000, 41_060):
                plant = PLANTS["seat"](seed, case, table)
                status, got, _ = policy(Port(plant), None)
                if not plant.damage and status == "done" and not plant.truth(got):
                    bad += 1
        leaks[name] = bad
    assert leaks["official"] == 0, leaks
    assert leaks["dither-while-gripped"] > 20, leaks
    assert leaks["confirm-while-gripped"] > 20, leaks


def test_seat_refuses_a_carrier_placed_outside_the_gripper_cradle():
    """放偏超出夹爪兜住的范围只能重取，而且必须在松爪之前判出来。"""
    from experiments.cerebellum.v1.library_params import params
    from experiments.cerebellum.v1.plants import PLANTS, Port
    from policies.cerebellum_v1.learned import POLICIES

    table = params()
    for seed in range(42_000, 42_030):
        plant = PLANTS["seat"](seed, "far-place", table)
        status, _, reason = POLICIES["seat"](Port(plant), None)
        assert status != "done" and reason == "placed-too-far", (seed, status, reason)
        assert plant.gripped, seed   # 还夹着，所以可以原样重取


def test_seat_needs_a_second_quantity_not_just_the_offset_probe():
    """歪着坐住时横向读数完全正常，所以只读一个量的策略会报完成。

    这一条是机械臂线在接触模型上踩出来的（杯子绕两指连线摆动），本线的数值装置原先
    也没有这个自由度。加了倾角之后，只看位移探头的对照策略会漏，正式策略不漏。
    """
    from experiments.cerebellum.v1 import wrong_order
    from experiments.cerebellum.v1.library_params import params
    from experiments.cerebellum.v1.plants import PLANTS, Port
    from policies.cerebellum_v1.learned import POLICIES

    table = params()
    leaks = {}
    for name, policy in (("offset-only", wrong_order.seat_offset_only),
                         ("official", POLICIES["seat"])):
        bad = 0
        for seed in range(43_000, 43_080):
            plant = PLANTS["seat"](seed, "tilted", table)
            status, got, _ = policy(Port(plant), None)
            if not plant.damage and status == "done" and not plant.truth(got):
                bad += 1
        leaks[name] = bad
    assert leaks["official"] == 0, leaks
    assert leaks["offset-only"] >= 40, leaks


def test_the_two_seat_bounds_never_substitute_for_each_other():
    """1.0 mm 是「载体还能归位」，0.43 mm 是「归位后准到下一步能用」，两者不是一回事。

    器件库那边提醒过：锥孔换来的容错不要当成判据放宽的理由。这条测试盯住两件事——
    两个数确实不同，而且重取用的是归位范围、放行用的是精度预算，没有互相顶替。
    """
    from experiments.cerebellum.v1.library_params import params
    from experiments.cerebellum.v1.plants import PLANTS, Port

    table = params()
    seat = table["seat"]
    assert seat["cradle_mm"][1] > seat["accept_mm"][1] * 2, seat
    spec = PLANTS["seat"](1, "normal", table).spec()
    assert spec["cradle_mm"] >= seat["cradle_mm"][0]
    assert spec["accept_mm"] == seat["accept_mm"][0]

    # 放偏落在归位范围内但超过精度预算：必须先归位再确认，不能因为「还能归位」就放行。
    plant = PLANTS["seat"](2, "normal", table)
    port = Port(plant)
    plant.place("carrier-a")
    plant.error = 0.8          # 在 1.0 的归位范围内，远超 0.43 的预算
    plant.release()
    assert plant.error <= seat["accept_mm"][0], plant.error


def test_the_aim_budget_chain_adds_up_and_the_gantry_is_the_largest_term():
    """对中预算是一条链，不是一个数。链上任何一项变大，落座预算就要一比一地缩。"""
    from experiments.cerebellum.v1.library_params import lib, params, span

    p = lib()
    chain = {
        "gantry": span(p, "aim.gantry_mm")[1],
        "seat": span(p, "seat.accept_offset_mm")[1],
        "tube_in_bore": span(p, "aim.tube_in_bore_mm")[1],
        "pin": span(p, "seat.pin_clearance_mm")[1],
        "septum": span(p, "aim.septum_centring_mm")[1],
    }
    total = sum(chain.values())
    tolerance = span(p, "needle.aim_tolerance_mm")[1]
    assert total <= tolerance, (chain, total, tolerance)
    assert max(chain, key=chain.get) == "gantry", chain
    # 仿真里的对中抽样上限就是这条链的合计，不是另外拍的一个数。
    assert abs(params()["pierce"]["aim_mm"][1] - total) < 1e-9


def test_the_two_sealing_routes_share_every_skill_but_the_opening_step():
    """两条密封路线的差别只该有开口那一步，其余技能必须是同一份。"""
    from experiments.cerebellum.v1.variants import one

    _, pierce_used, _ = one("gantry", "pierce", 70_000_000)
    _, capopen_used, _ = one("gantry", "capopen", 70_000_000)
    shared = set(pierce_used) & set(capopen_used)
    assert "pierce" not in capopen_used
    assert {"fetch", "lid", "press"} <= set(capopen_used)
    # 穿刺路线的九个技能里，除了穿刺本身，其余八个都要出现在开盖路线里。
    assert set(pierce_used) - shared == {"pierce"}, sorted(set(pierce_used) - shared)


def test_the_machine_axis_carries_no_assumed_number():
    """机械臂的跨台定位误差库里没有，所以不许在代码里替它假设一个数。"""
    from experiments.cerebellum.v1.variants import MACHINES, headroom

    assert MACHINES["arm"]["place_mm"] == MACHINES["gantry"]["place_mm"]
    h = headroom()
    # 能用的那个数是余量换算出来的机构上限，不是重复性。
    assert 0.5 < h["machine_limit_mm"] < 0.6, h
    assert h["headroom_mm"] > 0, h


def test_an_over_budget_aim_chain_refuses_instead_of_bending_the_needle():
    """对中预算超了，技能要拒判，不能硬扎——弯针是换件，不是重试。"""
    from experiments.cerebellum.v1.variants import arm_sweep

    rows = arm_sweep(rungs=(2.0,), n=120)
    row = rows[0]
    assert not row["fits"], row
    assert row.get("false-release", 0) == 0, row
    assert row.get("damage", 0) == 0, row
    assert row.get("refused", 0) > 0, row


def test_completion_is_explained_by_a_per_well_and_a_per_order_rate():
    """完成率要能由每孔拒判和整单拒判两个数算出来，孔数变了也对得上。

    对不上就说明孔与孔之间有耦合，那比完成率本身更该查。
    """
    from experiments.cerebellum.v1.scale import sweep

    rows = sweep(n=20, start=74_000_000)
    for row in rows:
        assert abs(row["completion"] - row["compound_model"]) <= 0.12, row
    # 每孔拒判不该随孔数变（它是耗材的性质），整单拒判也不该。
    pierce = [r for r in rows if r["seal"] == "pierce"]
    spread = max(r["per_well_refusal"] for r in pierce) - min(r["per_well_refusal"] for r in pierce)
    assert spread < 0.03, pierce


def test_the_measured_value_swap_names_only_the_skills_that_read_the_key():
    """换实测值之后的重跑范围，要按「谁读了这个键」算，不能波及不相干的技能。"""
    from experiments.cerebellum.v1.swap_measured import plan

    out = plan({"septum.puncture_force_n": {"range": [3.1, 7.4], "source": "measured"}})
    assert out["skills_to_retrain"] == ["pierce"], out["skills_to_retrain"]
    assert out["orders_to_rerun"] is True
    assert "curve" in out["unaffected_skills"]
    # 没有变化的键不该触发任何重跑。
    same = plan({"septum.puncture_force_n": {"range": [2.0, 8.0], "source": "measured"}})
    assert same["skills_to_retrain"] == [], same


def test_the_tip_skill_does_not_claim_a_cleanliness_it_cannot_bound():
    """换件技能放行的含义是「没有粗残留」，不是「干净」。

    器件库那条线对过口径：称量判据 0.02 mg 对 2 µL 模板步相当于 1% 携带，而 qPCR 能
    检出个位数拷贝。所以这一路够不到洁净度，它必须把这件事显式交出去，不能让上层
    把「称出来干净」当成「没有携带」。
    """
    from experiments.cerebellum.v1.library_params import params
    from experiments.cerebellum.v1.plants import PLANTS, Port
    from policies.cerebellum_v1 import learned

    table = params()
    plant = PLANTS["tip"](1, "normal", table)
    status, value, _ = learned.POLICIES["tip"](Port(plant))
    assert status == "done"
    assert value["bounds_carryover"] is False, value
    assert value["floor_mg"] == table["tip"]["residue_limit_mg"][0], value
    # 这条下限换成体积（水 1 mg 约 1 µL），对 2 µL 的模板步就是 1% 的携带——
    # 而 qPCR 能检出个位数拷贝，所以这一路够不到洁净度，差着三个量级。
    carryover_share = value["floor_mg"] / 2.0
    assert carryover_share >= 0.01, carryover_share
