"""One additional known contradiction per action, on a copy of each normal observation.

The labels are for humans only. No challenge code or plant state enters a policy.
"""

from copy import deepcopy


def duplicate_cell(o):
    for row in o["cells"]:
        if "empty" in row:
            row[row.index("empty")] = o["item"]
            return
    raise ValueError("no empty cell")


def incompatible_tools(o):
    name, task, unit, lo, hi, ready = o["tools"][0]
    o["tools"].append([name, task, unit, lo, hi, not ready])


def self_request(o):
    key = o["key"]
    o["request"][1] = o["request"][0]
    o["ack"] = [key, *o["request"]]
    if key in o["registry"]:
        o["registry"][key] = o["request"][:]


def repeated_well(o):
    for k in ("binding", "sample"):
        o[k][-1].append(o[k][-1][0])


def wrong_request(o):
    field = "targets" if "targets" in o else "sources"
    key = next(iter(o[field]))
    o["tolerance"] = o[field][key]
    o[field][key] = 0


def repeated_neighbour(o):
    other = next(v for k, v in o["before"].items() if k != o["slot"] and v != "empty")
    for k in ("before", "after"):
        o[k]["adjacent"] = other


def invalid_clock(o):
    shift = o["start"] + 1
    o["start"] -= shift
    o["finish"] -= shift
    for pair in o["samples"]:
        pair[0] -= shift


def remove_axis(*keys):
    def alter(o):
        for k in keys:
            o[k].pop()

    return alter


def set_at(key, index, value):
    def alter(o):
        o[key][index] = value

    return alter


def nested(key, outer, inner, value):
    def alter(o):
        o[key][outer][inner] = value

    return alter


def swap(*keys):
    def alter(o):
        for k in keys:
            seq = o[k]
            seq[1], seq[2] = seq[2], seq[1]

    return alter


def bad_source(o):
    o["record"][2] = o["receiver"] = o["source"]


def no_gain(o):
    o["after"] = o["before"][:]
    o["correction_mg"] = 0.1


def stale_order(o):
    o["order"] = o["locks"][o["home"]] = "free"


def wrong_location(o):
    for k in ("observed", "checkpoint"):
        o[k]["occupancy"] = "empty"


def short_curve(o):
    o["checks"] = [o["checks"][0]] * 2


def invalid_phase(o):
    o.update(phase=[0, 1, 2], drive=[0, 1, 0])


def replace(**fields):
    return lambda o: o.update(deepcopy(fields))


# These fixtures model contradictions in the specific C2 interface, not general
# assertions about real equipment. Control inputs come from the same trace.
CHECKS = {
    "PLAN01": ("负版本号与许可同时出现", replace(revision=-1, approved=-1)),
    "PLAN02": ("工单号冒用空闲标志", replace(order="free")),
    "PLAN03": ("制动断开被当成真值", replace(brake="off")),
    "PLAN04": ("同一工具同时就绪和离线", incompatible_tools),
    "PLAN05": (
        "同一动作重复申请排他资源",
        lambda o: o["jobs"][0][1].append(o["jobs"][0][1][0]),
    ),
    "NAV01": (
        "目标距离超出控制步数上限",
        lambda o: o.update(goal=[o["start"][0] + 1200, 0]),
    ),
    "NAV02": ("锁扣故障码冒充锁定", lambda o: o["latches"].append(2)),
    "NAV03": ("随车盖状态为打开", replace(cover="open")),
    "NAV04": ("缺少离站起始记录", lambda o: o.update(exit_mm=o["exit_mm"][-1:])),
    "NAV05": ("障碍物半径为负", nested("obstacles", 0, 2, -1)),
    "ID01": ("站口坐标同步缺轴", remove_axis("mark", "transform", "expected")),
    "ID02": ("读码置信度超过 1", nested("reads", 0, 3, 1.2)),
    "ID03": ("邻件半径为负", nested("others", 0, 2, -1)),
    "ID04": ("灰度图含负像素", nested("image", 0, 0, -1)),
    "ID05": ("复拍中途改变图像尺寸", lambda o: o["frames"][-1].pop()),
    "ID06": ("两个孔出现同一件", duplicate_cell),
    "ID07": ("换位时间早于场景起点", replace(moved_at=-1)),
    "PICK01": ("夹持对象标记为空", replace(item="empty")),
    "PICK02": ("夹爪和物件同步回落", swap("jaw", "object_z")),
    "PICK03": ("带件途中在手信号报错", set_at("held", 0, 2)),
    "PICK04": ("落座与目标坐标同时缺轴", remove_axis("point", "seat")),
    "PICK05": ("退爪途中重新靠近", swap("distances")),
    "PICK06": ("邻格存在重复占位编号", lambda o: o["spots"].update(aux1="Q", aux2="Q")),
    "PICK07": ("退出确认使用否定字符串", replace(withdrawn="no")),
    "PICK08": ("目标件高度为负", lambda o: o["heights"].update({o["item"]: -1})),
    "DOCK01": (
        "中位数附近找不到相互一致的两次读数",
        replace(reads=[[-0.19, 0], [0.19, 0], [0, 1.5]], reference=[0, 0]),
    ),
    "DOCK02": (
        "只有终点读数没有探入过程",
        lambda o: o.update(
            depth=[o["goal"]] * len(o["depth"]), force=[0] * len(o["force"])
        ),
    ),
    "DOCK03": ("所有读数均在孔外", replace(depth=[-1, -2, -3], force=[0, 0, 0])),
    "DOCK04": ("空位标志充当工具号", replace(tool="empty", scan="empty")),
    "DOCK05": ("请求与实读同时漏掉批次", remove_axis("request", "observed")),
    "DOCK06": ("工具中心坐标缺轴", remove_axis("wrist", "tip", "nominal")),
    "STORE01": ("已有库存含重复编号", replace(known=["old", "old"])),
    "STORE02": (
        "不同物件共用一格",
        lambda o: o["candidates"].append(["other", *o["candidates"][0][1:]]),
    ),
    "STORE03": ("推出前后邻件编号重复", repeated_neighbour),
    "STORE04": (
        "交接后原支撑重新介入",
        replace(support=[[1, 0], [0, 1], [1, 1], [0, 1]], tilt=[0] * 4),
    ),
    "STORE05": ("空盘点单被当作核销完成", replace(book={}, seen={}, receipts={})),
    "OPEN01": ("解锁返回否定字符串", replace(unlocked="no")),
    "OPEN02": (
        "行程和反馈均为零",
        lambda o: o.update(span=0, reads=[0] * len(o["reads"])),
    ),
    "OPEN03": ("通道未清空却确认缩回", replace(clear="no")),
    "OPEN04": ("回锁反馈为错误码", replace(locked=2)),
    "OPEN05": ("撤离后仍在施力", set_at("force", -1, 1)),
    "OPEN06": ("反向载荷超过限值", set_at("force", 0, -12)),
    "OPEN07": ("空位冒充板盖编号", replace(lid="empty", scans=["empty", "empty"])),
    "OPEN08": (
        "回位前发生二次逆转",
        replace(angle=[-200, 0, -200, 0], torque=[0.2] * 4),
    ),
    "OPEN09": ("覆盖清单重复计数", lambda o: o["covered"].append(o["covered"][0])),
    "TIP01": ("所领耗材盒无可用孔", lambda o: o.update(holes=["spent"] * o["size"])),
    "TIP02": (
        "孔位预约超出盒长",
        lambda o: o["claims"].update({str(len(o["holes"])): "other"}),
    ),
    "TIP03": ("兼容清单重复登记同一工具", lambda o: o["compatible"].append(o["tool"])),
    "TIP04": ("同一孔重复记为已收集", lambda o: o["spent"].append(o["hole"])),
    "TIP05": ("封闭确认是离线字符串", lambda o: o["seals"].update(bin="off")),
    "TIP06": ("固体箱剩余件数非整数", lambda o: o["bins"].update(solid_count=1.5)),
    "TIP07": (
        "负空白掩盖残留上界",
        lambda o: o.update(blank=-o["lod"], residue=o["limit"] - o["lod"]),
    ),
    "CAL01": ("范围声明含第三个端点", lambda o: o["span"].append(600)),
    "CAL02": ("参考增量仅由修正量产生", no_gain),
    "CAL03": ("密度不确定区间触及零", lambda o: o.update(u_rho=o["rho"])),
    "CAL04": ("重复单个内点充当两次独立复核", short_curve),
    "VOL01": ("目标容差覆盖零交付", lambda o: o.update(tolerance=o["amount"])),
    "VOL02": (
        "同一版本存在冲突的曲线",
        lambda o: o["curves"].append(
            {**o["curves"][0], "slope": 1, "expires": o["now"]}
        ),
    ),
    "VOL03": ("占用量为布尔值", replace(occupied_ul=False)),
    "VOL04": ("虚拟行程出现负起点", set_at("position", 0, -1)),
    "VOL05": ("归一信号超过通道量程", replace(signal=[1.1, 1.1])),
    "VOL06": ("使用校准版本的时间为负", replace(now=-1)),
    "VOL07": ("清退状态仍为待确认", replace(disposed="pending")),
    "VOL08": ("清单含零目标且容差不足以区分", wrong_request),
    "VOL09": ("来源清单含零贡献请求", wrong_request),
    "VOL10": (
        "路线与回执同时重复端点",
        lambda o: o.update(**{k: o[k] + [o[k][0]] for k in ("route", "receipts")}),
    ),
    "VOL11": ("来源与接收端相同", bad_source),
    "MASS01": (
        "加入正参考件后读数反降",
        replace(tare=[0] * 4, standard=[-0.05] * 4, certified_mg=0.05),
    ),
    "MASS02": ("净增量为负却报告交付", lambda o: o.update(series=[o["tare"] - 1] * 4)),
    "MASS03": ("两条通道与目标均为负量", replace(target=-1, net=-1, independent=-1)),
    "MASS04": ("载量超过原库存", replace(before=1, after=0, load=1.1, minimum=1)),
    "MASS05": ("达到目标后仍有追加记录", lambda o: o["pulses"].append(1)),
    "MIX01": ("驱动倒转但跟随信号仍递增", invalid_phase),
    "MIX02": ("整段轨迹退化为单点", replace(path=[[0, 0]] * 4, target=[[0, 0]] * 4)),
    "MIX03": (
        "指令和实际角度均静止",
        lambda o: o.update(
            requested=[0] * len(o["angles"]), angles=[0] * len(o["angles"])
        ),
    ),
    "MIX04": ("采样间隔是布尔值", replace(dt=True)),
    "MIX05": ("回收账量为负", nested("records", 0, slice(2, 4), [0.1, -0.1])),
    "MIX06": ("布尔值冒充区域参考读数", replace(reference=True)),
    "MIX07": (
        "参考比例超出零到一",
        replace(components={"A": 1, "B": 99}, reference={"A": -0.005, "B": 1.005}),
    ),
    "DEV01": ("工单号冒充物件号", self_request),
    "DEV02": (
        "同一动作键出现异件完成记录",
        lambda o: o["events"].append([o["key"], "other", *o["events"][0][2:]]),
    ),
    "DEV03": (
        "当前观测已撤销旧许可",
        lambda o: o["frames"].append([o["item"], False, False]),
    ),
    "DEV04": ("采样窗口始于时钟起点前", invalid_clock),
    "DEV05": ("平衡信号处于离线状态", replace(balanced="off")),
    "DEV06": (
        "空位被记作输出编号",
        replace(outputs={"slot": "empty"}, assigned={"slot": "empty"}),
    ),
    "DEV07": ("读数绑定重复孔名", repeated_well),
    "DEV08": ("传感采样时刻为负", replace(time=-1, now=0)),
    "LOG01": ("空闲锁被伪作持有凭证", stale_order),
    "LOG02": ("结果记录版本为负", replace(version=-1)),
    "LOG03": (
        "跨工单复用持久凭证",
        lambda o: o["posted"].update(previous=["other", o["ack"][2]]),
    ),
    "LOG04": ("关单历史已有重复订单", replace(closed=["prior", "prior"])),
    "ERR01": ("冻结时采用乱序历史", lambda o: o["history"].reverse()),
    "ERR02": ("重启前后均声称持有空位", wrong_location),
    "ERR03": (
        "同键关联两件不同物品",
        lambda o: o["events"].append([o["key"], "other", o["events"][0][2]]),
    ),
    "ERR04": (
        "隔离区与远端重复登记同一件",
        lambda o: o["inventory"]["remote"].extend(o["inventory"][o["spill"]]),
    ),
    "ERR05": (
        "卡停后出现丢失支撑的证据",
        lambda o: o["samples"].append(["gate", 0, 0, False]),
    ),
    "ERR06": ("恢复队列无任何状态", replace(states={})),
}


def alter(key, obs):
    changed = deepcopy(obs)
    CHECKS[key][1](changed)
    if changed == obs and repr(changed) == repr(obs):
        raise ValueError(f"ineffective mutation {key}")
    return changed
