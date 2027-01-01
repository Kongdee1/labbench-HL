"""CH1 工单、仿真工位和固定工单程序。不接大模型。"""

import random
from dataclasses import dataclass

from experiments.chemistry.ch1.plant import BASE_DENSITY, KHP_MOLAR_MASS
from experiments.chemistry.ch1.baseline import Stop
from experiments.chemistry.ch1.handling import BUFFER_KA, Feeder, Rinse
from experiments.chemistry.ch1.lab import hydroxide_scale
from experiments.chemistry.ch1.tail import excess_bound, late_uptake
from experiments.chemistry.ch1.world import LabCup

from .exclusion import check_exclusion, reference
from .contract import DONE, REFUSED, UNCERTAIN, Refused, Result, Uncertain
from .orchestrator import Run
from .titration import (CONTROL_LIMIT, RANGE_LIMIT, TITRATION_SKILLS, UNKNOWN_MAX_G, titration_channel,
                        titration_digests)

ALIQUOT_ML = 10.0
CUP_FAULTS = ("probe_drift", "scale_bias", "undissolved", "leak", "probe_stuck", "pump_stall",
              "probe_spikes")
BOTTLE_ML = 130.0  # 器件库规定的单瓶装液量
MEAN_EXCESS_LIMIT = 1.35  # 三次平行取平均；开发起点上正常最高 1.30，含 5% 极弱酸最低 1.48
HIDDEN_FACTOR, HIDDEN_FLOOR = 1.65, 1e-4  # 单侧 95%；单杯噪声下限 mmol
HIDDEN_SHARE, LATE_PH = 0.009, 9.4  # 从终点算起的份额上限；第二判据的起点
LATE_MMOL = 6e-4  # 从 pH 9.4 算起的上限 mmol。不随酸量放宽：干净样品的这个量与浓度无关
CONTROL_MMOL = (1.6e-3, 1.6e-3)  # 质控样相对空白的上限 mmol
BLANK_SPREAD_G = 0.012
SAMPLE_RANGE = (0.297, 1.05)  # 每杯酸量 mmol。取 10 mL 对应 0.03–0.1 mol/L，取 20 mL 对应 0.015–0.05；更少时分不清 1% pKa 11 酸
BENCH_FAULTS = ("swapped_vessel", "scales_disagree", "base_expired", "control_wrong",
                "feeder_empty", "feeder_runaway", "feeder_slow", "clumps", "probe_fouled",
                "dead_conductivity", "dirty_rinse_water", "damp_standard", "one_short_aliquot",
                "pipette_bias", "trap_expired", "one_dirty_blank", "dirty_blanks")


@dataclass(frozen=True)
class TitrationOrder:
    order: str
    samples: tuple
    replicates: int = 3
    control_molar: float = 0.05
    solid_mg: float = 250.0
    blanks: int = 3
    controls: int = 5  # 质控样是隐藏酸判据的参照。五份时一瓶碱液只够一个样品，两个样品要减到三份，停机会多一些
    aliquot_ml: float = ALIQUOT_ML  # 样品取样量；质控样固定 10 mL
    approved: bool = True
    exclusions: tuple = ()  # （样品号，记录编号@指纹）：排除更弱的酸的凭据，由程序从记录库取出核对

    def vessels(self):
        """杯号到（种类，样品号）。空白、基准、质控和样品都占固定杯位。"""
        groups = [("water", "BLANK", self.blanks), ("solid", "KHP", self.replicates),
                  ("acid", "CONTROL", self.controls)]
        groups += [("acid", s, self.replicates) for s in self.samples]
        return {f"cup-{name}-{i + 1}": (kind, name) for kind, name, n in groups for i in range(n)}

    def base_needed_ml(self):
        """最坏情况的碱液用量：每个空白 1.0，基准和质控按 1.1 倍，样品按单杯上限。"""
        per_sample = self.replicates * UNKNOWN_MAX_G / BASE_DENSITY
        known = (self.replicates * self.solid_mg / KHP_MOLAR_MASS + self.controls * self.control_molar * ALIQUOT_ML) * 10
        return 1.0 * self.blanks + 1.1 * known + per_sample * len(self.samples)

    def check(self):
        if not self.order or not self.samples:
            raise Refused("order:incomplete")
        if not self.approved:
            raise Refused("order:unapproved")
        if self.blanks < 2:
            raise Refused("controls:no-blank")
        if min(self.replicates, self.controls) < 2:
            raise Refused("controls:no-replicates")
        if not 0.01 <= self.control_molar <= 0.1:
            raise Refused("controls:control-out-of-range")
        if self.aliquot_ml not in (10.0, 20.0):
            raise Refused("order:aliquot-not-validated")
        if self.base_needed_ml() > BOTTLE_ML:
            raise Refused("supply:base-insufficient")
        names = ("BLANK", "KHP", "CONTROL", *self.samples)
        if len(set(names)) != len(names):
            raise Refused("order:duplicate-sample")


class TitrationBench:
    """仿真工位。truth 只供判分，技能和工单程序都不读。"""

    def __init__(self, order, seed=0, faults=(), truth=None, target=None, mixture=(), world=None, bottle_ml=BOTTLE_ML,
                 records=(), today=100, **cup_options):
        """mixture 是 (份额, Ka) 列表，只替换样品里的醋酸，truth 仍是总酸。"""
        unknown = set(faults) - set(CUP_FAULTS) - set(BENCH_FAULTS)
        if unknown:
            raise ValueError(f"unknown fault: {sorted(unknown)[0]}")
        self._records, self.today = {r["id"]: r for r in records}, today
        self._rng, self._faults = random.Random(seed), set(faults)
        self._target, self._vessels, self._mixture = target, order.vessels(), tuple(mixture)
        rng = self._rng
        self._base = rng.uniform(0.095, 0.105)
        self.truth = dict(truth or {s: rng.uniform(0.3, 1.0) / order.aliquot_ml for s in order.samples})
        self._molar = {**self.truth, "CONTROL": order.control_molar * (
            1.03 if "control_wrong" in self._faults else 1.0)}
        self._aliquot = order.aliquot_ml
        self._options, self._cups, self._dosed, self._solid = cup_options, {}, set(), {}
        self._feeders, self._rinses, self._clean = {}, {}, set()
        self._world, self._bottle = dict(world or {}), {"left": bottle_ml}

    def record(self, name):
        """记录库：按编号取原件，没有就是 None。"""
        return self._records.get(name)

    def precondition(self, name, p):
        vessel = p.get("vessel")
        kind = self._vessels.get(vessel, (None,))[0]
        return {"vessel-known": vessel in self._vessels, "solid-vessel": kind == "solid",
                "water-vessel": kind == "water", "base-valid": not {"base_expired", "trap_expired"} & self._faults,
                "not-yet-dosed": vessel not in self._dosed, "solid-empty": vessel not in self._feeders,
                "solid-loaded": vessel in self._solid, "probe-checked": vessel in self._cups,
                "probe-clean": vessel in self._clean}.get(name, False)

    def cup(self, vessel):
        if vessel not in self._cups:
            kind, name = self._vessels[vessel]
            # target 为空时故障影响所有杯，否则只影响指定样品。
            hit = [f for f in CUP_FAULTS if f in self._faults and self._target in (None, name)]
            options = dict(self._options, fault=hit[0] if hit else None, bottle=self._bottle,
                           world=self._world if self._target in (None, name) else None)
            if kind == "solid":
                mmol = self._solid[vessel] / KHP_MOLAR_MASS * (0.97 if "damp_standard" in self._faults else 1)
                self._cups[vessel] = LabCup(self._rng, "khp", mmol, self._base, solid=True, **options)
            else:
                mmol = 0.0 if kind == "water" else self._molar[name] * (self._aliquot if name in self.truth else ALIQUOT_ML)
                mmol *= 0.97 if "pipette_bias" in self._faults else 1.0
                if "one_short_aliquot" in self._faults and vessel.endswith("-2") and name in self.truth:
                    mmol *= 0.95
                if kind == "water" and ("dirty_blanks" in self._faults or (
                        "one_dirty_blank" in self._faults and vessel.endswith("-2"))):
                    mmol = 0.01
                mix = self._mixture if name in self.truth else ()
                extra = tuple((mmol * share, ka) for share, ka in mix)
                main = mmol * (1 - sum(share for share, _ in mix))
                self._cups[vessel] = LabCup(self._rng, "acetic", main, self._base, extra=extra, **options)
        return self._cups[vessel]

    def _fault(self, *names):
        return next((f for f in names if f in self._faults), None)

    def feeder(self, vessel):
        return self._feeders.setdefault(vessel, Feeder(self._rng, self._fault("feeder_empty", "feeder_runaway", "feeder_slow", "clumps")))

    def replace_empty_cup(self, vessel):
        """撤走给料过量、尚未加水的杯，换上同号空杯。"""
        del self._feeders[vessel]

    def load_solid(self, vessel):
        self._solid[vessel] = self._feeders[vessel]._mass

    def rinse(self, vessel):
        return self._rinses.setdefault(vessel, Rinse(self._rng, self._fault("probe_fouled", "dead_conductivity", "dirty_rinse_water")))

    def mark_clean(self, vessel):
        self._clean.add(vessel)

    def start(self, vessel):
        """电极进杯：没洗掉的缓冲液随它带进去。"""
        self._cups[vessel].tare()
        self._cups[vessel]._extra += ((self._rinses[vessel]._carried_mmol(), BUFFER_KA),)

    def mark_dosed(self, vessel):
        self._dosed.add(vessel)

    def weigh(self, vessel):
        shift = 5.0 if "scales_disagree" in self._faults else 0.0
        mg = self._solid[vessel]
        # 每台读三次取平均，只读一次时正常噪声偶尔会超出两秤允许差
        read = lambda offset: mg + offset + sum(self._rng.gauss(0, 0.3) for _ in range(3)) / 3
        return read(0.0), read(shift)

    def identity(self, vessel):
        name = self._vessels[vessel][1]
        if "swapped_vessel" in self._faults and name not in ("BLANK", "KHP", "CONTROL"):
            name = f"{name}-other"
        return [vessel, name]


class _Halt(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status, self.reason = status, reason


def run_titration(order, bench):
    """空白、标定、质控、样品依次进行。

    公共环节出错就整单停。单个样品出错只扣下该样品，其余继续，最后整单不记为 done。
    """
    channel, values = titration_channel(), {}
    run = Run(order=order.order, status=DONE, frozen=titration_digests())
    run.values = values
    groups, late = {}, {}

    def call(name, **params):
        result = TITRATION_SKILLS[name](bench, channel, **params)
        run.results.append(result)
        if not result.ok:
            raise _Halt(result.status, f"{name}:{params.get('vessel', '')}:{result.reason}")
        return result.value

    def judge(key, obs):
        """工单级判据，与技能一样入台账。"""
        try:
            value = channel.value(key, obs, judge=True)
        except Uncertain as e:
            run.results.append(Result("order-check", UNCERTAIN, None, str(e), steps=channel.taken()))
            raise _Halt(UNCERTAIN, str(e)) from None
        run.results.append(Result("order-check", DONE, value, steps=channel.taken()))
        return value

    def grams(vessel, name, **expected):
        call("bind_vessel", vessel=vessel, sample=name)
        probe = call("check_probe", vessel=vessel)
        call("clean_probe", vessel=vessel)
        mass = call("dose_to_endpoint", vessel=vessel, **probe, **expected)
        call("verify_probe", vessel=vessel, offset_ph=probe["offset_ph"])
        return mass - water

    def strength(vessel):
        for spare in (1, 0):
            try:
                call("dose_solid", vessel=vessel, target_mg=order.solid_mg, tolerance_mg=15.0)
                break
            except _Halt as halt:  # 过量没法往回取，只能换一只空杯重给，每杯最多换一次
                if not (spare and halt.reason.endswith("solid-overshoot")):
                    raise
                bench.replace_empty_cup(vessel)
        mg = call("weigh_solid", vessel=vessel, target_mg=order.solid_mg, tolerance_mg=15.0)
        call("dissolve_to_clear", vessel=vessel)
        mmol = mg / KHP_MOLAR_MASS
        return mmol / grams(vessel, "KHP", expected_ml=mmol * 10)

    def evidence(skill, name):
        by = {(r.skill, r.params.get("vessel")): r.evidence for r in run.results if r.ok}
        return [by[skill, v] for v in groups[name]]

    def tail(name):
        """终点后多耗的碱液，分别从终点和 pH 9.4 算起。pH 用滴定后的 pH 10 缓冲液校准。"""
        blank = name == "BLANK"
        curves = [e["curve"] for e in evidence("measure_blank" if blank else "dose_to_endpoint", name)]
        probes = evidence("check_probe", name)
        drift = [7 + (e["buffer_10"] - p["offset_ph"] - 7) / p["slope"] - 10
                 for e, p in zip(evidence("verify_probe", name), probes)]
        density = base / BASE_DENSITY
        if blank:
            late["scale"] = hydroxide_scale(curves, density)
        late[name] = [[late_uptake(c, d, density, scale=late["scale"], start_ph=start)
                       for c, d in zip(curves, drift)] for start in (None, LATE_PH)]

    def hidden(name, acid):
        """质控样已知干净，基质相同，用它作参照；质控样自己以空白为参照。"""
        try:
            if name == "CONTROL":
                tail("BLANK")
            tail(name)
        except Stop as stop:  # 证据不够算上限，与超限一样不可信
            reason = str(stop).replace("_", "-")
            run.results.append(Result("order-check", UNCERTAIN, None, reason, steps=channel.taken()))
            raise _Halt(UNCERTAIN, reason) from None
        against, limits = ("BLANK", CONTROL_MMOL) if name == "CONTROL" else (
            "CONTROL", (HIDDEN_SHARE * acid, LATE_MMOL))
        for own, reference, limit in zip(late[name], late[against], limits):
            judge("CHEM20", {"bound_mmol": excess_bound(own, reference, HIDDEN_FLOOR, HIDDEN_FACTOR),
                             "limit_mmol": limit})

    def concentration(name):
        aliquot = ALIQUOT_ML if name == "CONTROL" else order.aliquot_ml
        found = [grams(v, name) * base / aliquot for v in groups[name]]
        ratios = [r.evidence["excess_ratio"] for r in run.results
                  if r.skill == "dose_to_endpoint" and r.params["vessel"] in groups[name]]
        value = judge("CHEM14", {"values": found, "limit": RANGE_LIMIT})
        hidden(name, value * aliquot)
        # 比值按空白实测的氢氧根标度修正，温度变化不会被误当成极弱酸
        judge("CHEM17", {"ratio": sum(ratios) / len(ratios) / late["scale"], "limit": MEAN_EXCESS_LIMIT})
        return value

    try:
        order.check()
        cited = dict(order.exclusions)
        run.exclusions = {s: check_exclusion(s, cited.get(s), bench.record, bench.today) for s in order.samples}
    except Refused as e:
        run.status, run.reason = REFUSED, str(e)
        return run
    for vessel, (_, name) in order.vessels().items():
        groups.setdefault(name, []).append(vessel)
    try:
        found = []
        for cup in groups["BLANK"]:
            probe = call("check_probe", vessel=cup)
            call("clean_probe", vessel=cup)
            found.append(call("measure_blank", vessel=cup, **probe))
            call("verify_probe", vessel=cup, offset_ph=probe["offset_ph"])
        water = judge("CHEM22", {"values": found, "limit": BLANK_SPREAD_G})
        base = judge("CHEM14", {"values": [strength(v) for v in groups["KHP"]], "limit": RANGE_LIMIT})
        control = concentration("CONTROL")
        judge("CHEM15", {"measured": control, "known": order.control_molar, "limit": CONTROL_LIMIT})
    except _Halt as halt:
        run.status, run.reason = halt.status, halt.reason
    else:
        for name in order.samples:
            try:
                found = concentration(name)
                judge("CHEM16", {"value": found * order.aliquot_ml, "low": SAMPLE_RANGE[0], "high": SAMPLE_RANGE[1]})
                values[name] = found
            except _Halt as halt:
                if run.ok:
                    run.status, run.reason = halt.status, f"{name}:{halt.reason}"
    run.ledger = channel.log
    return run


def recipe_record(sample, acids=((4.76, 1.0),), **changes):
    """自配样品的配料记录，acids 是（pKa，占总酸份额）。"""
    return {"id": f"BR-{sample}", "sample": sample, "method": "batch-record", "complete": True,
            "acids": [{"pka": k, "share": x} for k, x in acids], "valid_until": 130, **changes}


if __name__ == "__main__":
    import json
    records = [recipe_record(s) for s in ("s1", "s2")]
    demo = TitrationOrder("CH1-0001", ("s1", "s2"), controls=3,
                          exclusions=tuple((r["sample"], reference(r)) for r in records))
    result = run_titration(demo, TitrationBench(demo, seed=5, records=records))
    print(json.dumps({**result.summary(), "values_molar": result.values}, ensure_ascii=False, indent=2))
