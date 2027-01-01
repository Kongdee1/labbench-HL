"""技能层的契约测试：四种结果、证据齐全、孔位归属不出错。

这些测试只用仿真桩，不碰真实设备，也不修改任何已冻结的能力程序。
"""

import pytest

from policies.capabilities_v1.worker import ACTIONS
from experiments.capabilities.v1.judges import AUDIT
from skills import (
    Bench,
    Channel,
    Order,
    RESULTS,
    SKILLS,
    catalog,
    check_plan,
    default_plan,
    digests,
    run_order,
)
from skills.contract import DONE, FAILED, REFUSED, UNCERTAIN, Refused


def order(**kw):
    kw.setdefault("samples", ("s1", "s2", "s3"))
    return Order(order=kw.pop("order", "QP1-0001"), target="gapdh", **kw)


# ---- 技能表本身 ----


def test_catalog_declares_a_full_contract():
    entries = catalog()
    assert len(entries) == 7
    for entry in entries:
        assert entry["summary"]
        assert entry["requires"] and entry["ensures"] and entry["evidence"]
        assert entry["actions"]
        assert entry["results"] == list(RESULTS)
        for param in entry["params"]:
            assert param["name"] and param["type"]


def test_every_action_exists_in_the_frozen_catalog():
    known = set(ACTIONS) | set(AUDIT)
    used = {key for skill in SKILLS.values() for key in skill.actions}
    assert used <= known
    assert len(used) >= 20


def test_frozen_programs_are_fingerprinted():
    marks = digests()
    assert len(marks) == 6
    assert all(len(v) == 16 for v in marks.values())


# ---- 参数校验 ----


@pytest.mark.parametrize(
    "params,reason",
    [
        ({"well": "A1", "cycles": 6, "extra": 1}, "unknown-param:extra"),
        ({"well": "A1"}, "missing-param:cycles"),
        ({"well": "A1", "cycles": 2}, "cycles:below-minimum"),
        ({"well": "A1", "cycles": 600}, "cycles:above-maximum"),
        ({"well": "A1", "cycles": "6"}, "cycles:type"),
        ({"well": 1, "cycles": 6}, "well:type"),
    ],
)
def test_bad_params_are_refused_without_touching_anything(params, reason):
    o = order()
    bench = Bench(o)
    channel = Channel()
    result = SKILLS["mix_well"](bench, channel, **params)
    assert result.status == REFUSED
    assert result.reason == reason
    assert channel.log == []


def test_choices_are_enforced():
    o = order()
    result = SKILLS["pierce_and_reseal"](
        Bench(o),
        Channel(),
        source="mix-vessel",
        well="A1",
        port="port-z",
        amount_ul=18.0,
    )
    assert (result.status, result.reason) == (REFUSED, "port:choice")


def test_preconditions_refuse_before_any_action():
    o = order()
    bench = Bench(o)
    channel = Channel()
    result = SKILLS["mix_well"](bench, channel, well="H9", cycles=6)
    assert result.status == REFUSED
    assert result.reason == "requires:well-of-order"
    assert channel.log == []


# ---- 工单与计划 ----


@pytest.mark.parametrize(
    "kw,reason",
    [
        ({"controls": {"STD1": "B12", "STD2": "C12", "STD3": "D12"}}, "controls:no-template-control"),
        ({"controls": {"NTC": "A12"}}, "controls:no-curve"),
        ({"approved": False}, "order:unapproved"),
        ({"layout": {"s1": "A12", "s2": "B1", "s3": "C1"}}, "layout:duplicate-well"),
        ({"amount_ul": 0.0}, "order:amount"),
        ({"layout": {"s1": "A1"}}, "layout:unplaced:s2"),
    ],
)
def test_orders_without_their_own_controls_are_refused(kw, reason):
    o = order(**kw)
    run = run_order(o, Bench(o))
    assert run.status == REFUSED
    assert run.reason == reason
    assert run.results == []


def test_positive_control_replaces_the_standard_curve():
    o = order(controls={"NTC": "A12", "PTC": "B12"})
    assert run_order(o, Bench(o)).status == DONE


@pytest.mark.parametrize(
    "plan,reason",
    [
        ([{"skill": "fly", "params": {}}], "plan:0:unknown-skill:fly"),
        (
            [{"skill": "mix_well", "params": {"well": "H9", "cycles": 6}}],
            "plan:0:well-not-in-order:H9",
        ),
        (
            [
                {"skill": "mix_well", "params": {"well": "A1", "cycles": 6}},
                {"skill": "mix_well", "params": {"well": "A1", "cycles": 6}},
            ],
            "plan:duplicate-step",
        ),
    ],
)
def test_a_bad_plan_is_refused_whole(plan, reason):
    o = order()
    run = run_order(o, Bench(o), plan=plan)
    assert (run.status, run.reason) == (REFUSED, reason)


def test_default_plan_covers_every_well_and_skips_template_for_the_control():
    o = order()
    plan = check_plan(default_plan(o), o)
    wells = set(o.bindings().values())
    mixed = {s["params"]["well"] for s in plan if s["skill"] == "mix_well"}
    assert mixed == wells
    templates = {
        s["params"]["well"]
        for s in plan
        if s["skill"] == "meter_transfer" and s["params"]["part"] == "template"
    }
    assert templates == wells - {o.controls["NTC"]}


# ---- 整单 ----


def test_a_clean_order_finishes_with_evidence_for_every_step():
    o = order()
    run = run_order(o, Bench(o))
    assert run.status == DONE
    assert len(run.results) == len(default_plan(o)) + 1
    for result in run.results[1:]:
        declared = SKILLS[result.skill].evidence
        assert set(declared) <= set(result.evidence)
        assert result.steps


def test_the_ledger_records_every_action_with_its_fields():
    o = order()
    run = run_order(o, Bench(o))
    assert len(run.ledger) > 100
    assert all(step["action"] and step["fields"] for step in run.ledger)
    assert any(step["judge"] for step in run.ledger)


def test_two_identical_runs_agree():
    o = order()
    first, second = run_order(o, Bench(o)), run_order(o, Bench(o))
    assert first.summary() == second.summary()


# ---- 故障 ----


FAULTS = [
    ("wrong-id", FAILED, "fetch_carrier", "ID02"),
    ("unreadable-label", FAILED, "fetch_carrier", "ID02"),
    ("occupied-target", FAILED, "fetch_carrier", "ID03"),
    ("misseated", FAILED, "fetch_carrier", "PICK04"),
    ("rack-reversed", FAILED, "seat_and_lock", "ID06"),
    ("misaligned-port", FAILED, "pierce_and_reseal", "VOL11"),
    ("open-path", FAILED, "pierce_and_reseal", "VOL11"),
    ("collision", FAILED, "pierce_and_reseal", "VOL11"),
    ("seal", FAILED, "pierce_and_reseal", "OPEN09"),
    ("air-gap", FAILED, "meter_transfer", "VOL06"),
    ("wrong-receiver", FAILED, "meter_transfer", "VOL06"),
    ("short-delivery", UNCERTAIN, "meter_transfer", "VOL07"),
    ("tip-violation", UNCERTAIN, "meter_transfer", "VOL07"),
    ("stall", FAILED, "mix_well", "MIX01"),
    ("not-uniform", FAILED, "mix_well", "MIX07"),
    ("temperature", FAILED, "hand_off_device", "DEV04"),
    ("pending-device", FAILED, "hand_off_device", "DEV02"),
    ("no-release", FAILED, "hand_off_device", "DEV03"),
    ("swapped-well", FAILED, "attribute_reading", "DEV07"),
    ("blank-file", FAILED, "attribute_reading", "DEV07"),
    ("pending-step", FAILED, "attribute_reading", "LOG04"),
]


@pytest.mark.parametrize("fault,status,skill,action", FAULTS)
def test_each_fault_stops_at_the_right_step(fault, status, skill, action):
    o = order()
    run = run_order(o, Bench(o, [fault]))
    assert run.status == status
    assert run.reason.startswith(f"{skill}:{action}")
    assert run.results[-1].skill == skill


def test_a_short_delivery_is_uncertain_not_failed():
    """独立判分说不行，是结果不可信，不是动作失败。两者不能互相替代。"""
    o = order()
    run = run_order(o, Bench(o, ["short-delivery"]))
    assert run.status == UNCERTAIN
    judged = [s for s in run.ledger if s["judge"]]
    assert judged and "stop" in judged[-1]["out"]


def test_one_missing_well_is_uncertain_and_named():
    o = order()
    run = run_order(o, Bench(o, ["missing-one"]))
    assert run.status == UNCERTAIN
    assert run.reason == "attribute_reading:missing-well:A1"


def test_nothing_runs_after_a_stop():
    o = order()
    run = run_order(o, Bench(o, ["temperature"]))
    assert [r.status for r in run.results[:-1]] == [DONE] * (len(run.results) - 1)
    assert run.results[-1].status == FAILED
    assert not any(r.skill == "attribute_reading" for r in run.results)


# ---- 边界 ----


def test_volume_actions_never_see_balance_fields():
    """仓库规则：体积作业不得读秤。送进去就该被能力程序挡下。"""
    channel = Channel()
    with pytest.raises(Exception) as caught:
        channel.step(
            "VOL03",
            {
                "level": [12.0],
                "area": 80.0,
                "dead_ul": 0.0,
                "capacity_ul": 100.0,
                "occupied_ul": 0.0,
                "amount_ul": 10.0,
                "mass_mg": 1.0,
            },
        )
    assert "VOL03" in str(caught.value)


def test_an_unknown_action_fails_loudly():
    o = order()
    channel = Channel()
    result = SKILLS["mix_well"](
        Bench(o), Channel(actions={}, judges={}), well="A1", cycles=6
    )
    assert (result.status, result.reason) == (FAILED, "MIX01:unknown-action")
    assert channel.log == []


def test_gaps_are_declared_where_the_capability_table_has_none():
    assert SKILLS["pierce_and_reseal"].gaps
    assert any("97" in note for note in SKILLS["pierce_and_reseal"].gaps)
