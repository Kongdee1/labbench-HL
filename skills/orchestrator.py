"""编排器：按工单核对前置条件、逐步执行技能、核对证据与孔位归属。

这一层是普通程序，不是模型。大脑只提交计划（技能名加参数），能不能做、做没做成，
由这里按契约判断。非 done 就停，不自己改计划，也不替大模型猜。
"""

from dataclasses import dataclass, field

from .channel import Channel, digests
from .contract import DONE, REFUSED, UNCERTAIN, Refused, Result
from .qpcr import SKILLS


@dataclass
class Run:
    order: str
    status: str
    results: list = field(default_factory=list)
    reason: str = ""
    ledger: list = field(default_factory=list)
    frozen: dict = field(default_factory=dict)

    @property
    def ok(self):
        return self.status == DONE

    def summary(self):
        counts = {}
        for result in self.results:
            counts[result.status] = counts.get(result.status, 0) + 1
        return {
            "order": self.order,
            "status": self.status,
            "reason": self.reason,
            "steps": len(self.results),
            "by_status": counts,
            "actions": len(self.ledger),
            "frozen": self.frozen,
        }


def default_plan(order):
    """没有接大模型时用的确定性计划。步骤顺序就是物质流的顺序。"""
    bindings = order.bindings()
    plan = [
        {
            "skill": "fetch_carrier",
            "params": {
                "carrier": order.plate,
                "rack": "rack-01",
                "from_slot": "plate-home",
                "to_slot": "prep-01",
            },
        }
    ]
    wells = sorted(bindings.values())
    plan.append(
        {
            "skill": "seat_and_lock",
            "params": {"carrier": order.plate, "slot": "prep-holder", "well": wells[0]},
        }
    )
    for well in wells:
        for part, amount, port in (
            ("mix", order.amount_ul, "port-a"),
            ("template", order.template_ul, "port-b"),
        ):
            if part not in order.expected(well):
                continue
            source = "mix-vessel" if part == "mix" else f"template-{order.well_of()[well]}"
            plan.append(
                {
                    "skill": "pierce_and_reseal",
                    "params": {
                        "source": source,
                        "well": well,
                        "port": port,
                        "amount_ul": amount,
                    },
                }
            )
            plan.append(
                {
                    "skill": "meter_transfer",
                    "params": {
                        "source": source,
                        "destination": order.plate,
                        "well": well,
                        "part": part,
                        "amount_ul": amount,
                        "tolerance_ul": order.tolerance_ul,
                    },
                }
            )
        plan.append({"skill": "mix_well", "params": {"well": well, "cycles": 6}})
    plan.append(
        {
            "skill": "hand_off_device",
            "params": {
                "item": order.plate,
                "device": "thermocycler-01",
                "action_key": f"{order.order}-run",
                "version": "qp1-v1",
                "setpoint_c": 60.0,
                "band_c": 1.0,
            },
        }
    )
    plan.append(
        {
            "skill": "attribute_reading",
            "params": {
                "device": "thermocycler-01",
                "unit": "Cq",
                "version": "qp1-v1",
            },
        }
    )
    return plan


def check_plan(plan, order):
    """计划本身的检查。技能名、参数和孔位都要对得上，错了就整单拒绝。"""
    wells = set(order.bindings().values())
    seen = []
    for index, step in enumerate(plan):
        name = step.get("skill")
        if name not in SKILLS:
            raise Refused(f"plan:{index}:unknown-skill:{name}")
        params = step.get("params", {})
        SKILLS[name].bind(params)
        well = params.get("well")
        if well is not None and well not in wells:
            raise Refused(f"plan:{index}:well-not-in-order:{well}")
        seen.append((name, tuple(sorted(params.items()))))
    if len(set(seen)) != len(seen):
        raise Refused("plan:duplicate-step")
    return plan


def run_order(order, bench, plan=None, channel=None):
    """跑完一张工单。任何一步不是 done 就停在那里，原样上报。"""
    channel = channel or Channel()
    run = Run(order=order.order, status=DONE, frozen=digests())
    try:
        order.check()
        plan = check_plan(plan or default_plan(order), order)
        channel.step("PLAN01", bench.plan01())
    except Refused as e:
        run.status, run.reason = REFUSED, str(e)
        run.ledger = channel.log
        return run
    run.results.append(Result("order", DONE, order.order, "", {}, {"plan": len(plan)}, channel.taken()))
    for step in plan:
        skill = SKILLS[step["skill"]]
        result = skill(bench, channel, **step.get("params", {}))
        run.results.append(result)
        if not result.ok:
            run.status, run.reason = result.status, f"{skill.name}:{result.reason}"
            break
    else:
        bound = [r for r in run.results if r.skill == "attribute_reading"]
        if not bound:
            run.status, run.reason = UNCERTAIN, "no-readings"
    run.ledger = channel.log
    return run
