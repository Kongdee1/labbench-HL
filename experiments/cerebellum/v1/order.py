"""把八个技能接到 QP1 工单上：技能真的驱动装置，不再用仿真桩编造观测。

做法是给技能层的 Bench 换一个后端。Bench 原本直接给出「一切正常」的观测，这里改成
每次要动的时候真的跑一遍小脑技能：穿刺跑穿刺轴，计量跑泵，混匀跑混匀器，温控跑热台，
读数跑光学。技能停下，就按它停的原因让对应的能力编号停下，整张单停在那一步。
"""

from skills.bench import Bench
from skills.contract import Failed, Uncertain
from skills.order import Order
from skills.orchestrator import run_order

from policies.cerebellum_v1 import learned

from .plants import PLANTS, Port
from .run import LIBRARY

# 技能停下的原因分两类：动作被拦下算 failed，结果不可信算 uncertain。
UNTRUSTED = ("uncertain",)


class LiveBench(Bench):
    """用真实装置回答观测。faults 沿用 Bench 的那一套，另加 devices 指定装置故障。"""

    def __init__(self, order, faults=(), devices=None, seed=0, params=None):
        super().__init__(order, faults)
        self.devices = dict(devices or {})
        self.seed = seed
        self.params = params or LIBRARY
        self.runs = []

    # 可以原地重来一次的技能：换一个落点再试。穿刺顶到硬物往往是这一点不行，
    # 不是这张单不行。重试次数写在这里，便于单独统计。
    RETRY = {"pierce": 2, "seat": 2}

    def skill(self, group, key=None, **kw):
        """跑一个小脑技能，返回它的数值。停下就按结果类型抛出。

        key 固定这一件耗材的抽样：同一个孔的隔膜重试时还是同一张膜，换落点不会换膜。
        """
        for attempt in range(self.RETRY.get(group, 1)):
            try:
                return self.attempt(group, attempt, key, **kw)
            except Failed as e:
                last = e
        raise last

    def attempt(self, group, attempt=0, key=None, **kw):
        case = self.devices.get(group, "normal")
        tag = key if key is not None else f"{len(self.runs)}:{attempt}"
        plant = PLANTS[group](f"{self.seed}:{tag}", case, self.params)
        for name, value in kw.items():
            setattr(plant, name, value)
        status, value, reason = learned.POLICIES[group](Port(plant))
        self.runs.append({"group": group, "case": case, "status": status, "reason": reason,
                          "attempt": attempt, "seconds": round(plant.seconds, 2), "damage": plant.damage})
        self.seconds = getattr(self, "seconds", 0.0) + plant.seconds
        if plant.damage:
            raise Failed(f"{group}:{plant.damage}")
        if status in UNTRUSTED:
            raise Uncertain(f"{group}:{reason}")
        if status != "done":
            raise Failed(f"{group}:{reason}")
        return value, plant

    # ---- 下面每一个都替换掉 Bench 里编造的那一份观测 ----

    def vol11(self, port, source, well, amount_ul):
        # 同一个孔的隔膜是同一张：穿不透就是穿不透，换落点不会换来一张更软的膜。
        self.skill("pierce", key=f"septum:{well}")
        # 穿过去之后要找到液面才能吸：同一个源瓶的液面是同一个，所以按源瓶记键。
        self.skill("level", key=f"liquid:{source}")
        return super().vol11(port, source, well, amount_ul)

    def open09(self, well):
        self.skill("seal")
        return super().open09(well)

    def deliver(self, well, amount_ul, part="mix"):
        """真正交付多少，由泵的模型说了算，不再按指令值记账。"""
        _, plant = self.skill("meter", target=amount_ul)
        state = self.wells[well]
        before = state["volume_ul"]
        state["volume_ul"] = before + plant.delivered()
        state.setdefault("parts", {})
        state["parts"][part] = state["parts"].get(part, 0.0) + plant.delivered()
        self.skill("rinse")
        return before, state["volume_ul"]

    def pick04(self):
        """落座：由落座技能真的放一次、抖一次、确认一次。"""
        self.skill("seat")
        return super().pick04()

    def mix01(self, cycles):
        self.skill("mix")
        return super().mix01(cycles)

    def dev04(self, setpoint, band, steps=4, step_s=30):
        self.skill("thermal")
        return super().dev04(setpoint, band, steps, step_s)

    def readings(self):
        out = {}
        for well in sorted(self.wells):
            case = self.devices.get("curve", "normal")
            if self.order.well_of()[well] == "NTC":
                case = "negative"
            plant = PLANTS["curve"](f"{self.seed}:{well}", case, self.params)
            status, value, reason = learned.POLICIES["curve"](Port(plant))
            self.runs.append({"group": "curve", "case": case, "status": status, "reason": reason,
                             "well": well, "seconds": round(plant.seconds, 2), "damage": ""})
            # 报不出 Cq 的孔显式缺测，交给缺证检查，不猜一个数填进去。
            out[well] = "missing" if status != "done" else (0.0 if value is None else value)
        return out


def run(order=None, faults=(), devices=None, seed=0):
    order = order or Order(order="QP1-LIVE", target="gene-x", samples=("s1", "s2", "s3"))
    bench = LiveBench(order, faults, devices, seed)
    out = run_order(order, bench)
    return out, bench


if __name__ == "__main__":
    import json
    import sys
    devices = {}
    for arg in sys.argv[1:]:
        group, _, case = arg.partition("=")
        devices[group] = case or "normal"
    out, bench = run(devices=devices)
    print(json.dumps(out.summary(), ensure_ascii=False, indent=2))
    print("skill runs:", len(bench.runs), "stopped:",
          [r for r in bench.runs if r["status"] != "done"][:3])
    print("hours:", round(getattr(bench, "seconds", 0.0) / 3600, 2))
