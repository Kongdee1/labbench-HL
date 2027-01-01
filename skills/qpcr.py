"""QP1 用到的七个技能。每个技能都只做一件可核验的事。

命名统一用动词，参数只收大模型该填的东西。技能内部不认识工单，只认识参数和
现场观测，所以同一个技能可以被别的工单复用。
"""

from .contract import Param, Skill, Refused, Uncertain

PORTS = ("port-a", "port-b")


def _fetch(bench, channel, p):
    carrier, source, target = p["carrier"], p["from_slot"], p["to_slot"]
    quality = channel.value("ID02", bench.id02(carrier, p["rack"], source))
    gap = channel.value("ID03", bench.id03(target))
    channel.step("PICK04", bench.pick04())
    bench.slots[source] = "free"
    bench.slots[target] = carrier
    custody = channel.step("PICK06", bench.pick06(carrier, source, target))
    return target, {
        "identity": {"quality": quality, "carrier": carrier},
        "clearance": gap,
        "custody": custody["change"]["owner"],
    }


fetch_carrier = Skill(
    name="fetch_carrier",
    summary="把一个载体从一处取到另一处，并确认身份和去向。",
    params=(
        Param("carrier", str),
        Param("rack", str),
        Param("from_slot", str),
        Param("to_slot", str),
    ),
    requires=("carrier-known", "target-free"),
    ensures=("目标位承重", "原位已空", "同一件只在一处"),
    evidence=("identity", "clearance", "custody"),
    actions=("ID02", "ID03", "PICK04", "PICK06"),
    limits={"读码质量下限": 0.95, "邻位净距_mm": 1.0},
    run=_fetch,
)


def _seat(bench, channel, p):
    carrier, well = p["carrier"], p["well"]
    source = next((k for k, v in bench.slots.items() if v == carrier), None)
    if source is None or source == p["slot"]:
        raise Refused(f"carrier-not-here:{carrier}")
    index = channel.step("ID06", bench.id06(well, carrier))
    channel.step("PICK04", bench.pick04())
    bench.slots[source] = "free"
    bench.slots[p["slot"]] = carrier
    custody = channel.step("PICK06", bench.pick06(carrier, source, p["slot"]))
    return index["value"], {
        "well_map": index["change"]["index"],
        "seated": True,
        "custody": custody["change"]["owner"],
    }


seat_and_lock = Skill(
    name="seat_and_lock",
    summary="把载体坐进工位并复核架向与孔位映射。",
    params=(Param("carrier", str), Param("slot", str), Param("well", str)),
    requires=("carrier-known", "well-of-order", "seat-free"),
    ensures=("架向已核", "孔位可还原", "落座承重"),
    evidence=("well_map", "seated", "custody"),
    actions=("ID06", "PICK04", "PICK06"),
    limits={"落座偏差_mm": 1.0, "倾角_度": 2.0},
    run=_seat,
)


def _meter(bench, channel, p):
    well, amount = p["well"], p["amount_ul"]
    tolerance = p.get("tolerance_ul", 1.0)
    spec = channel.step("VOL01", bench.vol01(p["source"], p["destination"], well, amount, tolerance))
    left = channel.value("VOL03", bench.vol03(amount))
    ticks = channel.value("VOL02", bench.vol02(amount))
    discharge = channel.step(
        "VOL06", bench.vol06(ticks, well), {"compensation": 0.0}
    )
    before, after = bench.deliver(well, amount, p["part"])
    judged = channel.step(
        "VOL07",
        bench.vol07(well, before, after, amount, tolerance),
        judge=True,
    )
    return spec["value"], {
        "spec": spec["change"]["route"],
        "headroom_ul": left,
        "stroke": ticks,
        "discharge_ul": discharge["change"]["estimated_ul"],
        "independent_volume": judged["change"]["delivered_ul"],
    }


meter_transfer = Skill(
    name="meter_transfer",
    summary="按工单体积向指定孔交付液体，并用独立测量复核交付量。",
    params=(
        Param("source", str),
        Param("destination", str),
        Param("well", str),
        Param("part", str, choices=("mix", "template")),
        Param("amount_ul", float, unit="µL", minimum=1.0, maximum=60.0),
        Param("tolerance_ul", float, unit="µL", minimum=0.0, required=False),
    ),
    requires=("well-of-order",),
    ensures=("交付量在容差内", "体积与孔位逐笔留证", "不盲目补液"),
    evidence=("spec", "headroom_ul", "stroke", "discharge_ul", "independent_volume"),
    actions=("VOL01", "VOL03", "VOL02", "VOL06", "VOL07"),
    limits={"单次体积_µL": [1.0, 60.0], "默认容差_µL": 1.0},
    gaps=("独立测量目前由判分程序给出，实机需要第二路称重或液位传感器。",),
    run=_meter,
)


def _pierce(bench, channel, p):
    well = p["well"]
    served = channel.step(
        "VOL11", bench.vol11(p["port"], p["source"], well, p["amount_ul"])
    )
    seal = channel.step("OPEN09", bench.open09(well))
    bench.wells[well]["sealed"] = True
    return served["value"], {
        "supply": served["change"]["served"],
        "valve": served["change"]["valve"],
        "seal": seal["change"]["discarded"],
    }


pierce_and_reseal = Skill(
    name="pierce_and_reseal",
    summary="经穿刺口向封闭容器供液，并在供液后复核密封。",
    params=(
        Param("source", str),
        Param("well", str),
        Param("port", str, choices=PORTS),
        Param("amount_ul", float, unit="µL", minimum=1.0, maximum=60.0),
    ),
    requires=("well-of-order", "vessel-sealed"),
    ensures=("全程不开盖", "供给口对位", "供液后仍密封"),
    evidence=("supply", "valve", "seal"),
    actions=("VOL11", "OPEN09"),
    limits={"供给口偏位_mm": 0.5},
    gaps=(
        "穿刺动作本身在 97 项能力表里还没有编号，这里只核供给口与密封。",
        "重复穿刺后的密封与残留尚未验证，隔膜与针的规格据此再定。",
    ),
    run=_pierce,
)


def _mix(bench, channel, p):
    turns = channel.step("MIX01", bench.mix01(p["cycles"]))
    ratio = channel.step("MIX07", bench.mix07(p["well"]), judge=False)
    return turns["change"]["turns"], {
        "drive": turns["value"],
        "ratio_error": ratio["value"],
        "fractions": ratio["change"]["fractions"],
    }


mix_well = Skill(
    name="mix_well",
    summary="混匀一个孔，并对照独立配比参照复核组分比例。",
    params=(
        Param("well", str),
        Param("cycles", int, minimum=3, maximum=60),
    ),
    requires=("well-of-order", "vessel-sealed"),
    ensures=("驱动未失步", "组分比例符合参照"),
    evidence=("drive", "ratio_error", "fractions"),
    actions=("MIX01", "MIX07"),
    limits={"相位滞后_度": 5.0, "比例偏差": 0.02},
    run=_mix,
)


def _hand_off(bench, channel, p):
    item, device, key = p["item"], p["device"], p["action_key"]
    accepted = channel.step("DEV01", bench.dev01(key, item, device))
    bench.registry = accepted["change"]["registry"]
    bench.slots["device-01"] = item
    profile = channel.step("DEV04", bench.dev04(p["setpoint_c"], p["band_c"]))
    completion = channel.step("DEV02", bench.dev02(key, item, p["version"]))
    release = channel.step("DEV03", bench.dev03(item))
    bench.slots["device-01"] = "free"
    bench.slots["plate-home"] = item
    returned = channel.step("LOG01", bench.log01(item, "plate-home"))
    return completion["change"]["result"], {
        "receipt": accepted["change"]["accepted"],
        "profile": profile["change"]["interval"],
        "temperature_error_c": profile["value"],
        "completion": completion["change"]["result"],
        "release": release["change"]["retrieve"],
        "returned": returned["change"]["returned"],
    }


hand_off_device = Skill(
    name="hand_off_device",
    summary="把载体交给设备，核对温控记录和完成回执，再取回归位。",
    params=(
        Param("item", str),
        Param("device", str),
        Param("action_key", str),
        Param("version", str),
        Param("setpoint_c", float, unit="°C", minimum=4.0, maximum=99.0),
        Param("band_c", float, unit="°C", minimum=0.1, maximum=5.0),
    ),
    requires=("device-idle", "filled"),
    ensures=("回执唯一", "时温有记录", "取回另有许可", "实物已归还"),
    evidence=(
        "receipt",
        "profile",
        "temperature_error_c",
        "completion",
        "release",
        "returned",
    ),
    actions=("DEV01", "DEV04", "DEV02", "DEV03", "LOG01"),
    limits={"温度带宽_°C": 1.0, "取回帧预算": 2},
    gaps=("设备为模拟件，未接真实热循环仪与光学模块。",),
    run=_hand_off,
)


def _attribute(bench, channel, p):
    values = bench.readings()
    bound = channel.step("DEV07", bench.dev07(p["device"], p["unit"], values))
    saved = channel.step("LOG02", bench.log02(p["device"], p["version"]))
    required = sorted(values)
    closed = channel.step("LOG04", bench.log04(required))
    bench.closed = closed["change"]["closed"]
    if bound["change"]["missing"]:
        raise Uncertain(f"missing-well:{bound['change']['missing'][0]}")
    return bound["value"], {
        "binding": saved["change"]["outbox"]["binding"],
        "file": bound["change"]["file"],
        "unit": bound["change"]["unit"],
        "closeout": closed["value"],
    }


attribute_reading = Skill(
    name="attribute_reading",
    summary="把设备读数绑定到孔位并结单，缺测显式标记。",
    params=(
        Param("device", str),
        Param("unit", str, choices=("Cq", "RFU")),
        Param("version", str),
    ),
    requires=("order-open",),
    ensures=("读数与孔位一一对应", "缺测单列", "结单只做一次"),
    evidence=("binding", "file", "unit", "closeout"),
    actions=("DEV07", "LOG02", "LOG04"),
    limits={"缺测容许": 0},
    run=_attribute,
)


SKILLS = {
    skill.name: skill
    for skill in (
        fetch_carrier,
        seat_and_lock,
        meter_transfer,
        pierce_and_reseal,
        mix_well,
        hand_off_device,
        attribute_reading,
    )
}


def catalog():
    """大脑能看到的全部技能说明。"""
    return [skill.describe() for skill in SKILLS.values()]
