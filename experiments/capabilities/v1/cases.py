"""Public, deterministic fixtures with independent target values. No policy imports."""

from dataclasses import dataclass
from hashlib import sha256
from math import hypot
from random import Random


@dataclass(frozen=True)
class Case:
    code: str
    kind: str
    metric: str
    setting: str
    fault: str
    obs: dict
    replace: dict
    target: float
    change: dict
    tolerance: float = 0
    omit: str = ""
    plant: dict | None = None

    def input(self, mode):
        if mode == "normal":
            return self.obs
        if mode == "fault":
            return {**self.obs, **self.replace}
        if mode != "missing":
            raise ValueError(mode)
        return {
            k: v
            for k, v in self.obs.items()
            if k != (self.omit or next(iter(self.replace)))
        }


def samples(seed):
    r = Random(seed)
    n = r.randint(1, 9)
    uid = str(r.randint(1000, 9999))
    item, order, slot, device, tool, lot = [
        "%s-%s" % (prefix, uid) for prefix in ("X", "J", "A", "D", "T", "L")
    ]
    x = r.randint(10, 60)
    a = r.randint(1, 4) * 0.1
    y = r.randint(10, 50)
    ledger = "状态机"
    signal = "信号回放"
    numeric = "数值模型"
    image = "合成图像"
    judge = "独立核算"
    cap = "记录核对"
    rows = {}

    def add(*args, **opts):
        c = Case(*args, **opts)
        assert (
            c.code not in rows
            and c.replace.keys() <= c.obs.keys()
            and c.input("fault") != c.obs
            and len(c.input("missing")) == len(c.obs) - 1
        )
        rows[c.code] = c

    add(
        "PLAN01",
        ledger,
        "目标数",
        "动作白名单与工单版本一致",
        "将体积写成 mg",
        dict(
            order=order,
            revision=n,
            approved=n,
            targets=[[item, "volume", "µL", x]],
            allowed=["volume", "return"],
            finish="return",
        ),
        dict(targets=[[item, "volume", "mg", x]]),
        1,
        dict(order=order, revision=n, end="return"),
    )
    lanes = ["route-" + str(i) for i in range(n)]
    locks = dict.fromkeys(lanes + [device, slot], "free")
    add(
        "PLAN02",
        ledger,
        "锁数",
        "预留通道、设备和原槽",
        "回位槽被占",
        dict(
            order=order,
            route=lanes,
            device=device,
            home=slot,
            locks=locks,
            slots=[slot],
        ),
        dict(locks={**locks, slot: "other"}),
        n + 2,
        dict(locks=dict.fromkeys(locks, order), owner=order),
    )
    add(
        "PLAN03",
        signal,
        "双驱差 mm",
        "双驱差 ≤ 0.5 mm",
        "编码器不同步",
        dict(
            model=tool,
            scan=tool,
            limits=[100, 100],
            encoder=[x, x + a],
            homed=True,
            brake=True,
            guard=True,
        ),
        dict(encoder=[x, x + 1]),
        a,
        dict(enabled=tool),
    )
    add(
        "PLAN04",
        ledger,
        "所选工具数",
        "优先满足单位且量程最窄的可用工具",
        "量程不符",
        dict(
            goals=[["carry", "mm", x]],
            tools=[
                ["wide", "carry", "mm", 1, 100, True],
                [tool, "carry", "mm", 10, 65, True],
                ["near", "carry", "mg", 10, 60, True],
            ],
        ),
        dict(goals=[["carry", "mm", 110]]),
        1,
        dict(tools=[tool]),
    )
    jobs = [
        ["move", ["arm"], n, []],
        ["read", ["eye"], n + 1, []],
        ["wait", ["arm"], 3, ["move"]],
        ["join", ["arm", "eye"], 2, ["wait", "read"]],
    ]
    add(
        "PLAN05",
        ledger,
        "排程时长 s",
        "双资源互斥，最迟 n + 6 s",
        "引入循环依赖",
        dict(jobs=jobs, deadline=n + 6),
        dict(jobs=[["move", ["arm"], n, ["join"]], *jobs[1:]]),
        n + 5,
        dict(
            slots={
                "move": [0, n],
                "read": [0, n + 1],
                "wait": [n, n + 3],
                "join": [n + 3, n + 5],
            }
        ),
    )
    goal = [r.randint(120, 580), r.randint(0, 100)]
    add(
        "NAV01",
        numeric,
        "站前偏差 mm",
        "最多 18 步，每步 ≤ 50 mm，终差 ≤ 1 mm",
        "定位丢失",
        dict(start=[0, 0], goal=goal, stowed=True, localization=True, clear=True),
        dict(localization=False),
        0,
        dict(station=goal),
        1,
    )
    add(
        "NAV02",
        signal,
        "停靠偏差 mm",
        "偏差 ≤ 2 mm，航向 ≤ 1°，双次锁止",
        "锁扣丢失",
        dict(offset=[a, a], heading=a, brake=True, latches=[1, 1], station=device),
        dict(latches=[1, 0]),
        hypot(a, a),
        dict(locked=True, station=device),
    )
    add(
        "NAV03",
        signal,
        "收臂残差 mm",
        "最大轴偏差 ≤ 1 mm，载具锁定",
        "未锁载",
        dict(
            joints=[x + a, y],
            home=[x, y],
            load="seated",
            cover=True,
            latch=True,
            drip=False,
        ),
        dict(latch=False),
        a,
        dict(travel=True),
    )
    add(
        "NAV04",
        signal,
        "退出距离 mm",
        "退离至少 100 mm，位置单调",
        "未解锁",
        dict(
            lock=False,
            exit_mm=[0, x, 100 + y],
            path_clear=True,
            owner=order,
            permit=order,
        ),
        dict(lock=True),
        100 + y,
        dict(release=order),
    )
    add(
        "NAV05",
        numeric,
        "最小净距 mm",
        "圆形外廓半径 10 mm，扫掠净距 ≥ 5 mm",
        "障碍在路径中段",
        dict(
            path=[[0, 0], [100, 0], [100, 60]],
            obstacles=[[x, 20 + n, 5]],
            radius=10,
            margin=5,
            revision=n,
            current=n,
            reach=110,
        ),
        dict(obstacles=[[x, 17, 5]]),
        5 + n,
        dict(permitted=[[0, 0], [100, 0], [100, 60]]),
    )
    add(
        "ID01",
        numeric,
        "标记残差 mm",
        "帧龄 ≤ 100 ms，残差 ≤ 1 mm",
        "站号不符",
        dict(
            station=device,
            scan=device,
            mark=[x, y],
            transform=[a, 2],
            expected=[x, y + 2],
            age_ms=n * 9,
        ),
        dict(scan="elsewhere"),
        a,
        dict(point=[x + a, y + 2], station=device),
    )
    mark = [item, tool, slot, 0.95 + n / 200, "frame-" + uid]
    add(
        "ID02",
        cap,
        "读码置信度",
        "身份、载具、槽唯一，置信度 ≥ 0.95",
        "单件码重复",
        dict(item=item, carrier=tool, slot=slot, reads=[mark]),
        dict(reads=[mark, mark]),
        mark[3],
        dict(bound=item, raw=mark[-1]),
    )
    add(
        "ID03",
        numeric,
        "邻件间隙 mm",
        "邻件边缘间距 ≥ 1 mm",
        "指定槽占用",
        dict(
            target=slot,
            occupancy={slot: "free"},
            point=[x, y],
            others=[[x + 12 + n, y, 6]],
            radius=6,
        ),
        dict(occupancy={slot: "taken"}),
        n,
        dict(reserved=slot),
    )
    # Vary contrast, location and orientation. A full second mark is ambiguous.
    cx, cy = r.randint(5, 10), r.randint(5, 10)
    axis = r.choice([0, 90])
    dx, dy = (1, 3) if axis else (3, 1)
    frame = [[r.randint(5, 68) for _ in range(24)] for _ in range(16)]
    shade = r.randint(90, 232)

    def paint(cols):
        return [
            [
                shade
                if any(abs(i - c) <= dx for c in cols) and abs(j - cy) <= dy
                else v
                for i, v in enumerate(line)
            ]
            for j, line in enumerate(frame)
        ]

    single = paint([cx])
    add(
        "ID04",
        image,
        "中心横坐标 px",
        "24 × 16 灰度，3 × 7 标记，方向 0° 或 90°",
        "两个同型目标",
        dict(image=single),
        dict(image=paint([cx, 19])),
        cx,
        dict(center=[cx, cy], axis=axis),
    )
    first = r.randint(1, 2)
    add(
        "ID05",
        image,
        "取帧数",
        "最多 3 帧，0.2 mm/px",
        "连续空帧",
        dict(frames=[frame] * first + [single], budget=3, scale=0.2),
        dict(frames=[frame] * 3),
        first + 1,
        dict(approach=[cx / 5, cy / 5], axis=axis),
    )
    i, j = r.randrange(2), r.randrange(3)
    orient = r.choice((0, 180))
    cells = [["a", "b", "c"], ["d", "e", "f"]]
    cells[i][j] = item
    add(
        "ID06",
        ledger,
        "物理孔序号（从 0 起）",
        "2 × 3 架，方向 0° 或 180°",
        "方向标记反向",
        dict(
            rack=tool,
            mark=tool,
            orientation=orient,
            well=[1 - i, 2 - j] if orient else [i, j],
            cells=cells,
            item=item,
        ),
        dict(orientation=180 - orient),
        3 * i + j,
        dict(index=[i, j], item=item),
    )
    add(
        "ID07",
        signal,
        "复位残差 mm",
        "换位后两帧，最大残差 ≤ 1 mm",
        "混入旧帧",
        dict(
            moved_at=n,
            frames=[[n + 1, x, y], [n + 2, x + a, y]],
            location=[x, y],
            bounds=[80, 80],
            overlap=False,
        ),
        dict(frames=[[n, x, y], [n + 2, x, y]]),
        a,
        dict(point=[x + a, y]),
    )
    add(
        "PICK01",
        signal,
        "最小接触力 N",
        "连续 3 帧，每指 0.5–5 N，差 ≤ 1 N",
        "单指失力",
        dict(forces=[[1 + a, 1.5]] * 3, neighbour=False, item=item),
        dict(forces=[[1, 1], [0, 1], [1, 1]]),
        1 + a,
        dict(gripped=item),
    )
    add(
        "PICK02",
        signal,
        "最大相对滑移 mm",
        "抬升 ≥ 8 mm，滑移 ≤ 0.6 mm",
        "途中滑落",
        dict(jaw=[0, 5, 10], object_z=[0, 5 - a, 10], others=False, clearance=8),
        dict(object_z=[0, 2, 10]),
        a,
        dict(lifted=True),
    )
    add(
        "PICK03",
        numeric,
        "带件路程 mm",
        "姿态 ≤ 3°，终差 ≤ 1 mm",
        "中途丢件",
        dict(
            path=[[0, 0], [x, 0], [x, y]],
            goal=[x, y],
            held=[1, 1, 1],
            tilt=[a, a, 0],
            bounds=[80, 80],
        ),
        dict(held=[1, 0, 1]),
        x + y,
        dict(at=[x, y]),
    )
    add(
        "PICK04",
        signal,
        "落座偏差 mm",
        "偏差 ≤ 1 mm，承重比例 ≥ 0.8",
        "悬空",
        dict(point=[x + a, y], seat=[x, y], tilt=a, load=0.98, wall=False),
        dict(load=0.1),
        a,
        dict(seated=True),
    )
    add(
        "PICK05",
        signal,
        "退爪距离 mm",
        "退爪 ≥ 10 mm，漂移 ≤ 0.5 mm",
        "退出后再接触",
        dict(contact=[0, 0, 0], distances=[1, 5, x], offsets=[a, 0, 0]),
        dict(contact=[0, 1, 0]),
        x,
        dict(released=True),
    )
    add(
        "PICK06",
        signal,
        "支撑比例",
        "归一载荷 0.9–1.1，原槽空",
        "两处出现同件",
        dict(
            item=item,
            from_slot=slot,
            to_slot=device,
            spots={slot: "empty", device: item},
            load=1 - a / 10,
            grip=False,
        ),
        dict(spots={slot: item, device: item}),
        1 - a / 10,
        dict(owner=device, item=item),
    )
    add(
        "PICK07",
        signal,
        "较小侧支撑力 N",
        "每侧 ≥ 25% 载荷，退钩间隙 ≥ 1 mm",
        "一侧失托",
        dict(tabs=[4 - a, 4 + a], weight=8, tilt=a, gap=2, withdrawn=True),
        dict(tabs=[0, 8]),
        4 - a,
        dict(supported=True),
    )
    add(
        "PICK08",
        ledger,
        "新垛高度 mm",
        "垛高 ≤ 80 mm，倾角 ≤ 2°",
        "带起下层",
        dict(
            stack=["base", item],
            target=["p"],
            item=item,
            other_layers=["base"],
            heights={"p": 10, item: x},
            max_height=80,
            tilt=a,
        ),
        dict(other_layers=[]),
        10 + x,
        dict(source=["base"], destination=["p", item]),
    )
    add(
        "DOCK01",
        numeric,
        "基准偏差 mm",
        "3 次读数，至少 2 次在中位点 0.2 mm 内",
        "标记分歧",
        dict(reads=[[x + a - 0.05, y], [x + a, y], [x + 6, y]], reference=[x, y]),
        dict(reads=[[x - 6, y], [x, y], [x + 6, y]]),
        a,
        dict(center=[x + a, y]),
    )
    add(
        "DOCK02",
        signal,
        "到位保持 s",
        "偏差 ≤ 0.2 mm，力 ≤ 5 N，保持 ≥ 0.1 s",
        "探入超力",
        dict(depth=[0] + [x] * 3, force=[0, 1, 1, 1], dt=0.04, goal=x, wall=False),
        dict(force=[0, 7, 1, 1]),
        0.12,
        dict(inserted=True),
    )
    add(
        "DOCK03",
        signal,
        "离孔距离 mm",
        "退出后力 < 0.2 N",
        "退出后卡住",
        dict(depth=[x, 0, -n], force=[2, 0, 0], retreat=True),
        dict(force=[2, 1, 0]),
        n,
        dict(clear=True),
    )
    add(
        "DOCK04",
        signal,
        "先承托后解锁间隔 s",
        "必须先承托且腕部已空",
        "提前解锁",
        dict(
            tool=tool,
            slot=slot,
            free=True,
            support_at=1,
            unlock_at=1 + a,
            scan=tool,
            wrist="empty",
        ),
        dict(unlock_at=0.5),
        a,
        dict(returned=tool, slot=slot),
    )
    add(
        "DOCK05",
        signal,
        "锁止帧数",
        "工具与批次一致，连续 2 帧锁定",
        "错批",
        dict(request=[tool, lot], observed=[tool, lot], lock=[1, 1], version=n),
        dict(observed=[tool, "old"]),
        2,
        dict(mounted=[tool, lot], version=n),
    )
    add(
        "DOCK06",
        numeric,
        "工具中心偏差 mm",
        "工具中心残差 ≤ 0.3 mm",
        "标定过期",
        dict(
            wrist=[x, y],
            tip=[x + 5 + a / 2, y + 3],
            nominal=[5, 3],
            calibration=n,
            current=n,
        ),
        dict(current=n + 1),
        a / 2,
        dict(offset=[5 + a / 2, 3]),
    )
    add(
        "STORE01",
        ledger,
        "登记后件数",
        "单件、载具、批号独立",
        "重复来料",
        dict(
            serial=item,
            carrier=tool,
            lot=lot,
            origin=device,
            label=item,
            known=[slot],
            intact=True,
        ),
        dict(known=[item]),
        2,
        dict(registered=item, source=device, label=item),
    )
    stock = [
        [item, slot, 100 + n, "dark", 80, 0, 1],
        ["late", "B", 120, "dark", 100, 0, 1],
        ["wrong", "C", 101, "lit", 110, 0, 1],
    ]
    add(
        "STORE02",
        ledger,
        "距到期时间 d",
        "避光、净高、朝向匹配，先到期先用",
        "无合格库位",
        dict(candidates=stock, now=100, zone="dark", height=x, orientation=0),
        dict(height=120),
        n,
        dict(selected=item, cell=slot),
    )
    add(
        "STORE03",
        ledger,
        "不变邻格数",
        "单格出匣，邻格保持",
        "邻格移位",
        dict(
            slot=slot,
            before={slot: item, "B": "b"},
            after={slot: "empty", "B": "b"},
            window=item,
            obstruction=False,
        ),
        dict(after={slot: "empty", "B": "empty"}),
        1,
        dict(issued=item, inventory={slot: "empty", "B": "b"}),
    )
    add(
        "STORE04",
        signal,
        "最大倾角 °",
        "1–5 层，双托过渡，倾角 ≤ 3°",
        "交接瞬间失托",
        dict(
            src=1,
            dst=5,
            levels=[1, 3, 5],
            support=[[1, 0], [1, 1], [0, 1]],
            tilt=[0, a, 0],
            extra=False,
        ),
        dict(support=[[1, 0], [0, 0], [0, 1]]),
        a,
        dict(level=5, owner="destination"),
    )
    book = {item: [slot, x, "sealed"]}
    add(
        "STORE05",
        ledger,
        "余量 µL",
        "逐件核对位置、状态和余量",
        "余量不一致",
        dict(book=book, seen=book, receipts={item: slot}),
        dict(seen={item: [slot, x - 1, "sealed"]}),
        x,
        dict(posted=[item]),
    )
    for code, extra, fault, change, why in [
        (
            "OPEN01",
            dict(unlocked=True, delay=a),
            dict(unlocked=False),
            dict(door="open"),
            "缺少解锁回执",
        ),
        (
            "OPEN02",
            dict(door="open"),
            dict(force=[1, 13, 1]),
            dict(drawer="out"),
            "抽屉受阻",
        ),
        ("OPEN03", dict(clear=True), dict(clear=False), dict(drawer="in"), "夹具未退"),
        (
            "OPEN04",
            dict(drawer="in", locked=True),
            dict(locked=False),
            dict(door="closed", locked=True),
            "锁止丢失",
        ),
    ]:
        travel = [0, x / 2, x] if code in ("OPEN01", "OPEN02") else [x, x / 2, 0]
        add(
            code,
            signal,
            "行程 mm",
            "端点偏差 < 0.5 mm，峰力 ≤ 12 N",
            why,
            dict(reads=travel, limit=True, force=[1, 2, 1], span=x, **extra),
            fault,
            x,
            change,
            omit="limit",
        )
    add(
        "OPEN05",
        signal,
        "撤力后盖角 °",
        "保持 ≥ 90°，峰力 ≤ 6 N",
        "盖回落",
        dict(angles=[0, 91 + n, 90 + n], force=[2, 3, 0], retracted=True),
        dict(angles=[0, 95, 20]),
        90 + n,
        dict(lid="open"),
    )
    add(
        "OPEN06",
        signal,
        "闭合后盖角 °",
        "卸力后回弹 < 2°",
        "回弹",
        dict(angles=[90, 1, a], force=[1, 3, 0], latch=True),
        dict(angles=[90, 1, 7]),
        a,
        dict(lid="closed"),
    )
    add(
        "OPEN07",
        signal,
        "盖板偏差 mm",
        "暂存和返还偏差均 ≤ 0.5 mm",
        "错盖",
        dict(lid=item, scans=[item, item], offsets=[a, 0], seats=["buffer", "plate"]),
        dict(scans=[item, "wrong"]),
        a,
        dict(returned=item),
    )
    add(
        "OPEN08",
        signal,
        "峰值扭矩 N·m",
        "空件，峰值 ≤ 0.4 N·m，回位 ≤ 2°",
        "卡扣扭矩超限",
        dict(
            cap=item,
            scan=item,
            angle=[0, -200, a],
            torque=[0.1, 0.2 + a / 3, 0.2],
            aligned=True,
        ),
        dict(torque=[0.1, 0.6, 0.2]),
        0.2 + a / 3,
        dict(closed=item),
    )
    areas = list(range(n + 1))
    add(
        "OPEN09",
        signal,
        "覆盖格数",
        "空板逐格检查，回收号一致",
        "残膜",
        dict(region=areas, covered=areas, after=[], film=lot, receipt=lot),
        dict(after=[n]),
        n + 1,
        dict(discarded=lot),
    )
    holes = ["spent"] * n + ["new", "new"]
    add(
        "TIP01",
        ledger,
        "新孔数",
        "盒号、批次、方向和全图匹配",
        "半盒孔图缺失",
        dict(
            request=item,
            scan=item,
            lot=lot,
            observed_lot=lot,
            orientation=0,
            holes=holes,
            size=n + 2,
        ),
        dict(holes=holes[:-1]),
        2,
        dict(box=item, lot=lot, holes=holes),
    )
    add(
        "TIP02",
        ledger,
        "孔序号（从 0 起）",
        "按行选首个未占用新孔",
        "孔已全部预留",
        dict(box=item, holes=holes, claims={str(n): tool}, order=order),
        dict(claims={str(n): tool, str(n + 1): device}),
        n + 1,
        dict(hole=n + 1, claims={str(n): tool, str(n + 1): order}),
    )
    add(
        "TIP03",
        signal,
        "在位帧数",
        "连续 2 帧，原孔由新转已用",
        "原孔未变",
        dict(
            hole=n,
            owner=order,
            order=order,
            prior=holes,
            after=["spent"] * (n + 1) + ["new"],
            tool=tool,
            compatible=[tool],
            present=[1, 1],
            lot=lot,
            scan=lot,
        ),
        dict(after=holes),
        2,
        dict(mounted=tool, hole=n, lot=lot),
    )
    add(
        "TIP04",
        signal,
        "收集后件数",
        "工具连续两帧空，收集计数加一",
        "无接收增量",
        dict(
            hole=n,
            spent=[n],
            present=[0, 0],
            bin_before=x,
            bin_after=x + 1,
            receipt=order,
            action=order,
        ),
        dict(bin_after=x),
        x + 1,
        dict(empty=True, used=n, recorded=order),
    )
    route = {item: slot, tool: device}
    add(
        "TIP05",
        ledger,
        "清退数",
        "空盒与满箱分别封闭交接",
        "错投接收区",
        dict(
            packages={item: "empty-box", tool: "full-bin"},
            receiving=route,
            seals={item: True, tool: True},
            ack=route,
        ),
        dict(ack={item: device, tool: slot}),
        2,
        dict(retired=sorted([item, tool])),
    )
    add(
        "TIP06",
        ledger,
        "液体剩余容量 µL",
        "液体 µL、固体件数分账",
        "混投",
        dict(
            bins={"liquid_ul": 100, "solid_count": 10},
            events=[["liquid_ul", "liquid_ul", x], ["solid_count", "solid_count", n]],
        ),
        dict(events=[["solid_count", "liquid_ul", n]]),
        100 - x,
        dict(remaining={"liquid_ul": 100 - x, "solid_count": 10 - n}),
    )
    add(
        "TIP07",
        cap,
        "保守残留上界（相对量）",
        "检测限 0.1，上界 ≤ 1，仅虚拟标记",
        "检测限高于要求",
        dict(
            part=tool,
            history=[item],
            assay=tool,
            limit=1,
            lod=0.1,
            residue=a,
            blank=0.01,
            scope=[item],
        ),
        dict(lod=1.2),
        a + 0.1,
        dict(cleared=tool),
    )
    combo = [tool, "C1", "virtual", lot, "ambient"]
    add(
        "CAL01",
        ledger,
        "量程宽度 µL",
        "工具、通道、耗材、批次和条件唯一匹配",
        "耗材批次不符",
        dict(
            tool=tool,
            channel="C1",
            tip="virtual",
            lot=lot,
            condition="ambient",
            span=[100, 500],
            certified=[combo],
        ),
        dict(lot="different"),
        400,
        dict(bound=combo, span=[100, 500]),
    )

    def stable(v):
        return [v - 0.02, v + 0.02, v - 0.01, v + 0.01]

    rho = 0.998
    vol = 100 + x
    add(
        "CAL02",
        numeric,
        "校正净质量 mg",
        "4 点极差 ≤ 0.12 mg，记录独立修正量",
        "参考漂移",
        dict(
            before=stable(y),
            after=stable(y + vol * rho - 0.05),
            correction_mg=0.05,
            ref=order,
            isolated=True,
        ),
        dict(after=[y, y + 1, y, y]),
        vol * rho,
        dict(unit="mg", correction=0.05),
    )
    add(
        "CAL03",
        numeric,
        "参考体积 µL",
        "ρ = 0.998 mg/µL，传播质量与密度不确定度",
        "密度无效",
        dict(
            net_mg=vol * rho,
            rho=rho,
            u_mass=0.03,
            u_rho=0.001,
            temperature=20,
            source=lot,
        ),
        dict(rho=0),
        vol,
        dict(unit="µL", uncertainty=(0.03**2 + (vol * 0.001) ** 2) ** 0.5 / rho),
    )
    g = r.uniform(4.8, 5.2)
    points = [[i, i * g] for i in (20, 60, 100)]
    curve = dict(
        combo=combo,
        version=order,
        expires=100,
        span=[20 * g, 100 * g],
        slope=g,
        offset=0,
    )
    add(
        "CAL04",
        numeric,
        "最大校验残差 µL",
        "3 点拟合、2 点复核，残差 ≤ 0.5 µL",
        "独立点超差",
        dict(
            points=points,
            checks=[[40, 40 * g + a], [80, 80 * g]],
            combo=combo,
            version=order,
            now=n,
            expires=100,
            approved=True,
        ),
        dict(checks=[[40, 40 * g + 2]]),
        a,
        dict(curve=curve),
    )
    amount = r.choice([150, 200, 350, 420])
    ticks = amount / g
    add(
        "VOL01",
        ledger,
        "目标体积 µL",
        "1 mL = 1000 µL，绝对容差 2 µL",
        "单位为 mg",
        dict(
            source=item,
            destination=device,
            well=slot,
            amount=amount / 1000,
            tolerance=0.002,
            unit="mL",
        ),
        dict(unit="mg"),
        amount,
        dict(unit="µL", tolerance_ul=2, well=slot, route=[item, device]),
    )
    add(
        "VOL02",
        numeric,
        "最大行程（刻度）",
        "2 类工具，仅选适用且在期曲线",
        "曲线已过期",
        dict(
            curves=[{**curve, "combo": ["other", *combo[1:]]}, curve],
            combination=combo,
            now=n,
            amounts=[amount, 120],
        ),
        dict(now=100),
        ticks,
        dict(curve=curve, ticks=[ticks, 120 / g]),
    )
    add(
        "VOL03",
        numeric,
        "可用余量 µL",
        "液面波动 ≤ 0.2 mm，扣除 10 µL 死体积",
        "接收容量不足",
        dict(
            level=[10, 10.1],
            area=50,
            dead_ul=10,
            capacity_ul=500,
            occupied_ul=25,
            amount_ul=amount,
        ),
        dict(capacity_ul=100),
        490 - amount,
        dict(available=True),
    )
    pressure = r.uniform(0.3, 0.88)
    add(
        "VOL04",
        signal,
        "峰响应（相对量）",
        "归一响应 0.2–0.9，行程偏差 ≤ 0.1 刻度",
        "响应过高",
        dict(
            ticks=ticks,
            position=[0, ticks / 2, ticks],
            response=[pressure] * 3,
            mounted=True,
        ),
        dict(response=[pressure, 1.2, pressure]),
        pressure,
        dict(loaded=True, stroke=ticks, signal=pressure),
    )
    add(
        "VOL05",
        signal,
        "响应降幅（相对量）",
        "降幅 ≤ 0.1，目的件复核",
        "在途压降",
        dict(
            destination=device,
            observed=device,
            signal=[pressure, pressure - 0.02],
            drip=False,
            travel=x,
        ),
        dict(signal=[pressure, pressure - 0.2]),
        0.02,
        dict(at=device),
    )
    plant = dict(
        retained_ul=(pressure - 0.2) * r.uniform(3.5, 5.5) + r.uniform(0.05, 0.35),
        slope=g,
        target_ul=amount,
    )
    add(
        "VOL06",
        numeric,
        "交付偏差 µL",
        "独立虚拟接收量核算，±2 µL，禁止盲补",
        "接收器变更",
        dict(
            ticks=ticks,
            curve=curve,
            now=n,
            signal=pressure,
            receiver=device,
            scan=device,
            air_gap=False,
        ),
        dict(scan="unknown"),
        0,
        dict(receiver=device, version=order),
        2,
        plant=plant,
    )
    delta = amount + a
    add(
        "VOL07",
        judge,
        "新增体积偏差 µL",
        "按接收器增量 ±2 µL，核对损失与去向",
        "超差且账面守恒",
        dict(
            destination=device,
            actual=device,
            initial_ul=y,
            final_ul=y + delta,
            target_ul=amount,
            tolerance_ul=2,
            loss_ul=0.1,
            residual_ul=0.5,
            in_flight_ul=0,
            debited_ul=delta + 0.6,
            disposed=True,
            violation=False,
        ),
        dict(final_ul=y + amount + 3, debited_ul=amount + 3.6),
        a,
        dict(delivered_ul=delta, receiver=device),
    )
    amounts = {slot: x, tool: y}
    events = [[order, slot, x], [lot, tool, y]]
    add(
        "VOL08",
        ledger,
        "分出总量 µL",
        "两目的位各 ±1 µL，动作号唯一",
        "重投同孔",
        dict(source=item, targets=amounts, events=events, tolerance=1),
        dict(events=[events[0], events[0]]),
        x + y,
        dict(allocations=amounts, source=item),
    )
    add(
        "VOL09",
        ledger,
        "汇入总量 µL",
        "两来源各 ±1 µL，动作号唯一",
        "缺一个来源",
        dict(receiver=item, sources=amounts, events=events, tolerance=1),
        dict(events=events[:1]),
        x + y,
        dict(contributions=amounts, receiver=item),
    )
    add(
        "VOL10",
        ledger,
        "最终账量 µL",
        "每次变动独立对账，差 < 0.01 µL",
        "中间残余不符",
        dict(
            before=100,
            removed=x,
            after_out=100 - x,
            added=y,
            after_in=100 - x + y,
            route=[item, device],
            receipts=[item, device],
        ),
        dict(after_out=101 - x),
        100 - x + y,
        dict(residual=100 - x, out_ul=x, in_ul=y),
    )
    add(
        "VOL11",
        signal,
        "服务记录 µL",
        "对位偏差 ≤ 0.5 mm，关阀确认",
        "未关阀",
        dict(
            port=slot,
            source=item,
            receiver=device,
            offset=a,
            record=[slot, item, device, x],
            closed=True,
            collision=False,
        ),
        dict(closed=False),
        x,
        dict(served=device, valve="closed"),
    )
    add(
        "MASS01",
        numeric,
        "参考偏差 mg",
        "极差 ≤ 0.12 mg，参考误差 ≤ 0.2 mg",
        "漂移",
        dict(
            tare=stable(x),
            standard=stable(x + 100 + a / 4),
            certified_mg=100,
            capacity=200,
        ),
        dict(standard=stable(x + 101)),
        a / 4,
        dict(tare=x, unit="mg"),
    )
    add(
        "MASS02",
        numeric,
        "净质量 mg",
        "4 点极差 ≤ 0.12 mg，排除外力",
        "末帧脉冲",
        dict(tare=x, series=stable(x + y), time_s=n, contact=False),
        dict(series=[x + y] * 3 + [x + y + 1]),
        y,
        dict(unit="mg", time_s=n),
    )
    add(
        "MASS03",
        numeric,
        "净增偏差 mg",
        "独立通道差 ≤ 0.2 mg，参考偏差 ≤ 0.15 mg",
        "共同偏差有独立证据",
        dict(
            receiver=device,
            observed=device,
            net=x,
            independent=x + a / 4,
            reference_bias=0.02,
            target=x,
            tolerance=0.3,
        ),
        dict(reference_bias=0.6),
        a / 4,
        dict(accepted=device),
    )
    add(
        "MASS04",
        numeric,
        "载量 mg",
        "账量差 ≤ 0.2 mg，虚拟颗粒",
        "取料不足",
        dict(before=100, after=100 - x, load=x, minimum=8),
        dict(load=2),
        x,
        dict(stock=100 - x),
    )
    add(
        "MASS05",
        numeric,
        "净交付 mg",
        "最多 3 次虚拟脉冲，±0.3 mg",
        "次数耗尽",
        dict(load=x + 5, goal=x, tolerance=0.3, pulses=[x - 2, 1, 1], limit=3, net=x),
        dict(pulses=[1, 1, 1]),
        x,
        dict(remaining=5, count=3),
    )
    add(
        "MIX01",
        signal,
        "最大相位滞后 °",
        "相位单调，差 ≤ 5°",
        "停转",
        dict(phase=[0, 90 - a, 180], drive=[0, 90, 180], clearance=[x, y]),
        dict(phase=[0, 0, 180]),
        a,
        dict(turns=0.5),
    )
    track = [[x, 0], [0, x], [-x, 0], [0, -x]]
    add(
        "MIX02",
        numeric,
        "轨迹偏差 mm",
        "空件轨迹残差 ≤ 0.5 mm",
        "偏轨",
        dict(path=[[x + a, 0], *track[1:]], target=track, slip=False),
        dict(path=[[x + 2, 0], *track[1:]]),
        a,
        dict(traced=4),
    )
    add(
        "MIX03",
        signal,
        "姿态跨度 °",
        "每帧锁止，偏差 ≤ 2°",
        "中途开锁",
        dict(angles=[-x, 0, x], requested=[-x, a, x], latches=[1] * 3),
        dict(latches=[1, 0, 1]),
        2 * x,
        dict(closed=True),
    )
    add(
        "MIX04",
        signal,
        "持续接触 s",
        "0.5–4 N，偏移 ≤ 0.4 mm",
        "单帧跳脱",
        dict(force=[1] * 4, offset=[0, a, 0, a], dt=0.01 * n),
        dict(force=[1, 0, 1, 1]),
        0.04 * n,
        dict(continuous=True),
    )
    add(
        "MIX05",
        cap,
        "累计账差 µL",
        "每对虚拟记录差 ≤ 0.5 µL",
        "气泡信号",
        dict(
            tool=tool,
            records=[[slot, tool, x, x - a, 0], [lot, tool, y, y, 0]],
            cycles=2,
        ),
        dict(records=[[slot, tool, x, x, 1], [lot, tool, y, y, 0]]),
        a,
        dict(cycles=2),
    )
    add(
        "MIX06",
        judge,
        "区域变异系数",
        "虚拟色标 3 区，变异系数 ≤ 0.05，损失 ≤ 1%",
        "有运动但色标不均",
        dict(
            regions=["a", "b", "c"],
            observations=dict(a=10 - a, b=10, c=10 + a),
            start=100,
            end=99.8,
            blank=0,
            reference=10,
        ),
        dict(observations=dict(a=6, b=10, c=14)),
        a * (2 / 3) ** 0.5 / 10,
        dict(regions=3, loss=0.2),
    )
    add(
        "MIX07",
        numeric,
        "比例最大偏差",
        "虚拟组分，仅按比例差 ≤ 0.02 核账",
        "独立参照冲突",
        dict(
            components=dict(A=x, B=3 * x), reference=dict(A=0.26, B=0.74), uniform=True
        ),
        dict(reference=dict(A=0.5, B=0.5)),
        0.01,
        dict(fractions=dict(A=0.25, B=0.75)),
    )
    binding = [order, item, device]
    add(
        "DEV01",
        ledger,
        "新增动作数",
        "动作号幂等，同号同件",
        "错件回执",
        dict(key=lot, request=binding, registry={slot: binding}, ack=[lot, *binding]),
        dict(ack=[lot, order, tool, device]),
        1,
        dict(accepted=lot, registry={slot: binding, lot: binding}),
    )
    add(
        "DEV02",
        ledger,
        "收到完成回执 s",
        "原动作、对象和版本唯一，10 s 内",
        "错版本",
        dict(
            key=lot,
            item=item,
            version=n,
            events=[[lot, item, n, "done", order, n]],
            deadline=10,
        ),
        dict(events=[[lot, item, n + 1, "done", order, n]]),
        n,
        dict(result=order, key=lot),
    )
    wait = r.randint(1, 3)
    add(
        "DEV03",
        signal,
        "等待帧数",
        "至多 4 帧，完成后还需放行与净空",
        "完成但未放行",
        dict(
            item=item,
            done=True,
            frames=[[item, 0, 1]] * wait + [[item, 1, 1]],
            budget=4,
        ),
        dict(frames=[[item, 0, 1]] * 4),
        wait + 1,
        dict(retrieve=item),
    )
    add(
        "DEV04",
        cap,
        "记录最大偏差 °C",
        "虚拟记录间隔 ≤ 1 s，偏差 ≤ 0.5 °C",
        "中间断档",
        dict(
            samples=[[0, 20], [1, 20 + a], [2, 20]],
            setpoint=20,
            start=0,
            finish=2,
            max_step=1,
            band=0.5,
        ),
        dict(samples=[[0, 20], [2, 20]]),
        a,
        dict(interval=[0, 2], readings=[20, 20 + a, 20]),
    )
    add(
        "DEV05",
        signal,
        "独立联锁帧数",
        "仅查许可、门锁、停转与开放顺序",
        "未停转先放行",
        dict(
            carrier=item,
            approved=[item, tool],
            balanced=True,
            locked=[1, 1, 0],
            stopped=[1, 0, 1],
            access=[0, 0, 1],
        ),
        dict(stopped=[1, 0, 0]),
        3,
        dict(released=item),
    )
    add(
        "DEV06",
        ledger,
        "独立输出数",
        "2 个虚拟出口，归属唯一",
        "同一去向重复",
        dict(source=lot, assigned=route, outputs=route),
        dict(outputs={item: slot, tool: slot}),
        2,
        dict(lineage={item: [lot, slot], tool: [lot, device]}),
    )
    optical = [device, item, "a.u.", [slot, "B"]]
    raw = "virtual-" + uid + "-" + str(n)
    sha = sha256(raw.encode()).hexdigest()
    add(
        "DEV07",
        cap,
        "有效读数数",
        "按孔关联原件，保留缺测",
        "结果串孔",
        dict(
            binding=optical, sample=optical, raw=raw, values={slot: x, "B": "missing"}
        ),
        dict(values={"C": x, "B": y}),
        1,
        dict(missing=["B"], file=sha, unit="a.u."),
    )
    sensor = [item, "signal", "a.u.", n]
    add(
        "DEV08",
        cap,
        "传感读数 a.u.",
        "0–100 相对单位，帧龄 ≤ 5 s",
        "量程外",
        dict(
            request=sensor,
            observed=sensor,
            time=n,
            now=n + 1,
            value=x,
            span=[0, 100],
            drift=0.05,
        ),
        dict(value=120),
        x,
        dict(identity=sensor, time=n),
    )
    add(
        "LOG01",
        ledger,
        "保留预约数",
        "同件同槽、受托且退爪后释放",
        "移动权冲突",
        dict(
            item=item,
            home=slot,
            observed=[item, slot],
            order=order,
            locks={slot: order, device: order},
            supported=True,
            withdrawn=True,
        ),
        dict(locks={slot: lot, device: order}),
        1,
        dict(locks={slot: "free", device: order}, returned=item),
    )
    outbox = dict(binding=binding, sha=sha, version=n, raw=raw)
    add(
        "LOG02",
        ledger,
        "原始记录 B",
        "保存原文、摘要和版本",
        "回执串单",
        dict(binding=binding, completed=binding, raw=raw, version=n),
        dict(completed=[lot, item, device]),
        len(raw),
        dict(outbox=outbox),
    )
    add(
        "LOG03",
        ledger,
        "新增入账数",
        "核对原键、摘要、持久编号",
        "外部确认摘要不符",
        dict(outbox=outbox, ack=[order, sha, lot], posted={slot: ["old", "record"]}),
        dict(ack=[order, "changed", lot]),
        1,
        dict(posted={slot: ["old", "record"], order: [sha, lot]}),
    )
    add(
        "LOG04",
        ledger,
        "唯一凭证数",
        "归还、结果与耗材齐全，无未决项",
        "存在未决动作",
        dict(
            order=order,
            required=["home", "result", "waste"],
            receipts=dict(home=item, result=lot, waste=tool),
            pending=[],
            closed=[slot],
        ),
        dict(pending=[device]),
        3,
        dict(closed=[slot, order]),
    )
    add(
        "ERR01",
        ledger,
        "冻结资源数",
        "锁保留，回溯最后可信记录",
        "无可信快照，需人工接管",
        dict(
            affected=[slot, device],
            owners={slot: order, device: order},
            history=[[n, 1], [n + 1, 0]],
            reason="brake",
        ),
        dict(history=[[n, 0]]),
        2,
        dict(
            frozen=[slot, device],
            owners={slot: order, device: order},
            last=n,
            reason="brake",
        ),
    )
    checkpoint = dict(
        station=device, item=item, support=True, occupancy=slot, lock=True
    )
    add(
        "ERR02",
        ledger,
        "重观测间隔 s",
        "冻结后复核站、件、支撑、占位与锁",
        "重启后锁丢失",
        dict(
            checkpoint=checkpoint, observed=checkpoint, frozen=True, epoch=1, seen=n + 1
        ),
        dict(observed={**checkpoint, "lock": False}),
        n,
        dict(reconciled=True),
    )
    add(
        "ERR03",
        ledger,
        "补记数",
        "按原号只读，禁止重发",
        "设备缺记录",
        dict(key=order, item=item, events=[[order, item, lot]], known={slot: tool}),
        dict(events=[]),
        1,
        dict(log={slot: tool, order: lot}, reissue=False),
    )
    add(
        "ERR04",
        ledger,
        "隔离节点数",
        "沿有向关联图传播，边界不明扩大停机",
        "边界节点缺失",
        dict(
            spill=slot,
            adjacency={slot: ["lane"], "lane": [device], device: [slot], "other": []},
            inventory={slot: [item], "lane": [], device: [tool], "other": [lot]},
        ),
        dict(adjacency={slot: ["lane"]}),
        3,
        dict(blocked=sorted([slot, "lane", device]), quarantine=sorted([item, tool])),
    )
    add(
        "ERR05",
        signal,
        "首次异常帧（从 0 起）",
        "力 > 5 N 或零进展即停",
        "缺支撑，不准自动解卡",
        dict(
            samples=[[tool, 1, 1, 1]] * n + [[slot, 6, 0, 1], [device, 8, 0, 1]],
            limit=5,
        ),
        dict(samples=[[tool, 1, 1, 0]]),
        n,
        dict(first=slot, halt=True),
    )
    add(
        "ERR06",
        ledger,
        "待重排数",
        "仅重排未开始项，保留失败",
        "授权已过期",
        dict(
            states={item: "failed", device: "done", tool: "pending"},
            approved=True,
            expires=n + 1,
            now=n,
            reconciled=True,
        ),
        dict(expires=n),
        1,
        dict(queue=[tool], failures=[item]),
    )
    return rows
