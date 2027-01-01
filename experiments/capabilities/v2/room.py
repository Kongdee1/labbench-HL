"""Mobile stock-to-reader job. Empty articles and a simulated transaction service."""

import math
import json
from hashlib import sha256


def issue(s):
    d = s.state
    check = s.check
    bad = s.defect
    version = s.r.randint(1, 6)
    goals = [[s.item, "move", "item", 1]]
    approved = check(
        "PLAN01",
        order=s.order,
        revision=version,
        approved=version - int(bad("PLAN01")),
        targets=goals,
        allowed=["move", "return"],
        finish="return",
    )["change"]
    label = s.item
    d["inventory"] = {}
    record = check(
        "STORE01",
        serial=s.item,
        carrier=s.unit,
        lot=s.lot,
        origin="receiving",
        label=label,
        known=list(d["inventory"]),
        intact=not bad("STORE01"),
    )["change"]
    levels = list(range(1, 6))
    s.r.shuffle(levels)
    for rank, level in enumerate(levels):
        d["inventory"]["A" + str(level)] = (
            record["registered"] if rank == 0 else "other-" + str(level)
        )
    day = s.r.randint(1, 8)
    inventory = [
        [v, k, day + i + 1, "dark", 120, 0, True]
        for i, (k, v) in enumerate(d["inventory"].items())
    ]
    offer = check(
        "STORE02",
        candidates=inventory,
        now=day,
        zone="cold" if bad("STORE02") else "dark",
        height=110,
        orientation=0,
    )["change"]
    home = offer["cell"]
    if offer["selected"] != approved["plan"][0][0]:
        raise ValueError("wrong allocation")
    d.update(
        home=home,
        locks={
            home: "foreign" if bad("PLAN02") else "free",
            "lane": "free",
            "reader": "free",
        },
    )
    lease = check(
        "PLAN02",
        order=approved["order"],
        route=["lane"],
        device="reader",
        home=home,
        locks=d["locks"],
        slots=list(d["inventory"]),
    )["change"]
    d.update(locks=lease["locks"], lease=lease["reservation"])
    check(
        "PLAN03",
        model="portable",
        scan="portable",
        limits=[600, 600],
        encoder=[0, s.r.uniform(0, 0.15)],
        homed=True,
        brake=not bad("PLAN03"),
        guard=True,
    )
    tools = [
        ["pair", "move", "item", 1, 2, not bad("PLAN04")],
        ["probe", "sense", "pixel", 1, 10, True],
    ]
    d["tools"] = check("PLAN04", goals=[a[1:] for a in approved["plan"]], tools=tools)[
        "change"
    ]["tools"]
    jobs = [
        ["pick", ["arm", "lane"], 5, ["return"] if bad("PLAN05") else []],
        ["read", ["reader"], 3, ["pick"]],
        ["return", ["arm", "lane"], 6, ["read"]],
    ]
    d["schedule"] = check("PLAN05", jobs=jobs, deadline=20)["change"]["slots"]
    d.update(
        pos=[0.0, 0.0],
        locked=False,
        braked=True,
        cover=True,
        drawer=0,
        door=0,
        slots={"window": "empty", "nest": "empty", "reader": "empty"},
        tool=d["tools"][0],
    )
    return home


def travel(s, station, point):
    d = s.state
    parked = s.axis("arm", 0, 80)
    d["cover"] = not s.defect("NAV03")
    ready = s.check(
        "NAV03",
        joints=[d["arm"]],
        home=[0],
        load="seated" if not d.get("grip") else "suspended",
        cover=d["cover"],
        latch=parked["arrived"],
        drip=False,
    )
    if d["locked"]:
        leave(s)
    target = [float(point), 0.0]
    barrier = [0.5 * (d["pos"][0] + point), 10 if s.defect("NAV05") else 100, 12]
    path = s.check(
        "NAV05",
        path=[d["pos"], target],
        obstacles=[barrier],
        radius=30,
        margin=10,
        revision=2,
        current=2,
        reach=600,
    )["change"]["permitted"]
    motion = s.check(
        "NAV01",
        start=path[0],
        goal=path[-1],
        stowed=ready["change"]["travel"],
        localization=not s.defect("NAV01"),
        clear=d["locks"]["lane"] == s.order,
    )
    d["braked"] = False
    for xy in motion["change"]["path"][1:]:
        d["pos"] = [x + s.r.uniform(-0.04, 0.04) for x in xy]
        s.tick += 1
    d.update(braked=True, locked=not s.defect("NAV02"), at=station)
    error = [actual - want for actual, want in zip(d["pos"], target)]
    s.check(
        "NAV02",
        offset=error,
        heading=s.r.uniform(-0.2, 0.2),
        brake=d["braked"],
        latches=[int(d["locked"])] * 2,
        station=station,
    )
    s.check(
        "ID01",
        station=station,
        scan="other" if s.defect("ID01") else d["at"],
        mark=error,
        transform=target,
        expected=target,
        age_ms=20,
    )
    d["cover"] = False


def leave(s):
    d = s.state
    d["locked"] = s.defect("NAV04")
    if d["locked"]:
        distances = [0]
    else:
        d["retreat"] = 0
        distances = s.axis("retreat", 110, 160)["readings"]
        d["pos"][0] -= distances[-1]
    s.check(
        "NAV04",
        lock=d["locked"],
        exit_mm=distances,
        path_clear=True,
        owner=s.order,
        permit=d["locks"]["lane"],
    )
    d.update(at="lane", braked=True)


def door(s, opening):
    d = s.state
    axes = [("door", 80), ("drawer", 120)]
    if opening:
        d["door_lock"] = s.defect("OPEN01")
    for name, span in axes if opening else axes[::-1]:
        if name == "door":
            code = "OPEN01" if opening else "OPEN04"
            if not opening and d["drawer"] != 0:
                raise ValueError("interlock")
        else:
            code = "OPEN02" if opening else "OPEN03"
            if d["door"] != 80:
                raise ValueError("door")
        if d["door_lock"]:
            path = dict(readings=[0], forces=[0], arrived=False)
        else:
            path = s.axis(
                name,
                span if opening else 0,
                100,
                jam=code in {"OPEN02", "OPEN03"} and s.defect(code),
            )
        if code == "OPEN01":
            options = dict(unlocked=not d["door_lock"], delay=0.04)
        elif code == "OPEN02":
            options = dict(door=s.trusted["OPEN01"]["door"])
        elif code == "OPEN03":
            options = dict(clear=not d.get("grip"))
        else:
            d["door_lock"] = path["arrived"] and not s.defect(code)
            options = dict(drawer=s.trusted["OPEN03"]["drawer"], locked=d["door_lock"])
        s.check(
            code,
            reads=path["readings"],
            limit=path["arrived"],
            force=path["forces"],
            span=span,
            **options,
        )


def shuttle(s, outbound):
    d = s.state
    source = int(d["home"][1:])
    # Adjacent receiver is the presentation level of a separate elevator.
    a, b = source, 6 - source
    if a == b:
        b = 4
    if not outbound:
        a, b = b, a
    levels = list(range(a, b + (1 if b > a else -1), 1 if b > a else -1))
    d["elevator"] = (a - 1) * 50
    z = s.axis("elevator", (b - 1) * 50, 180, jam=s.defect("STORE04"))
    supports = []
    angles = []
    for i in range(11):
        offset = i / 10
        supports.append([int(offset < 0.8), int(offset > 0.2 and z["arrived"])])
        angles.append(math.degrees(math.atan(s.r.uniform(-0.12, 0.12) / 40)))
    d["level"] = 1 + d["elevator"] / 50
    s.check(
        "STORE04",
        src=a,
        dst=b,
        levels=levels,
        support=supports,
        tilt=angles,
        extra=not z["arrived"],
    )
    k = d["home"]
    if outbound:
        before = d["inventory"].copy()
        extension = s.axis("feed", 30, 80, jam=s.defect("STORE03"))
        if extension["arrived"]:
            d["slots"]["window"] = d["inventory"][k]
            d["inventory"][k] = "empty"
        s.check(
            "STORE03",
            slot=k,
            before=before,
            after=d["inventory"],
            window=d["slots"]["window"],
            obstruction=not extension["arrived"],
        )
    else:
        s.axis("feed", 0, 80)
        d["inventory"][k] = d["slots"]["window"]
        d["slots"]["window"] = "empty"
        ledger = {s.item: [k, 0, "sealed"]}
        observed = {
            d["inventory"][k]: [k, 0, "sealed" if not s.defect("STORE05") else "broken"]
        }
        s.check("STORE05", book=ledger, seen=observed, receipts={s.item: k})


def marker(s, cx, cy, visible):
    background = [[s.r.randint(8, 58) for x in range(23)] for y in range(17)]
    if visible:
        for row in background[cy - 1 : cy + 2]:
            row[cx - 3 : cx + 4] = [s.r.randint(102, 246) for _ in range(7)]
    return background


def scan(s, source, dest):
    d = s.state
    # Synthetic label of 16 binary cells plus parity. Save raw intensities.
    value = int(d["slots"][source][1:]) - 10000
    bits = f"{value:017b}"
    bits += str(bits.count("1") % 2)
    levels = [
        s.r.randrange(160, 240) if b == "1" else s.r.randrange(5, 60) for b in bits
    ]
    binary = "".join(str(int(v >= 110)) for v in levels)
    code = "I" + str(10000 + int(binary[:-1], 2))
    evidence = json.dumps(levels)
    read = [code, s.unit, source, 1 if binary.count("1") % 2 == 0 else 0, evidence]
    s.check(
        "ID02",
        item=s.item,
        carrier=s.unit,
        slot=source,
        reads=[read] * (2 if s.defect("ID02") else 1),
    )
    if s.defect("ID03"):
        d["slots"][dest] = "occupied"
    s.check(
        "ID03",
        target=dest,
        occupancy={dest: "free" if d["slots"][dest] == "empty" else "occupied"},
        point=[40, 40],
        others=[[90, 40, 10]],
        radius=12,
    )
    cx, cy = s.r.randrange(6, 16), s.r.randrange(4, 12)
    coarse = s.check("ID04", image=marker(s, cx, cy, not s.defect("ID04")))["change"]
    frames = [marker(s, cx, cy, False), marker(s, cx, cy, not s.defect("ID05"))]
    refined = s.check("ID05", frames=frames, budget=3, scale=0.2)["change"]
    d["approach"] = refined["approach"]
    cells = [["empty"] * 3 for _ in range(2)]
    x, y = s.r.randrange(2), s.r.randrange(3)
    cells[x][y] = code
    angle = s.r.choice([0, 180])
    if angle:
        cells = [row[::-1] for row in cells[::-1]]
    s.check(
        "ID06",
        rack=s.unit,
        mark=s.unit,
        orientation=180 - angle if s.defect("ID06") else angle,
        well=[x, y],
        cells=cells,
        item=s.item,
    )
    return math.dist(d["approach"], [k * 0.2 for k in coarse["center"]])


def transfer(s, source, dest):
    d = s.state
    if not d["locked"] or not d["braked"] or d["cover"]:
        raise ValueError("station interlock")
    err = scan(s, source, dest)
    item = d["slots"][source]
    total = s.r.uniform(1.5, 4)
    arm = s.axis("arm", 20, 90)
    margin = s.r.uniform(1.3, 2.2)
    center = s.r.uniform(-0.15, 0.15)
    reaction = [total * (0.5 + center), total * (0.5 - center)]
    if s.defect("PICK07"):
        reaction[0] = 0
    s.check(
        "PICK07",
        tabs=reaction,
        weight=total,
        tilt=abs(center),
        gap=margin,
        withdrawn=arm["arrived"],
    )
    width = 20 + margin
    jaw = s.axis("closure", width + 0.8, 45)
    loads = []
    for gap in jaw["readings"] + [jaw["readings"][-1]] * 2:
        loads.append([max(0, gap - width - side) * 2 for side in [center, -center]])
    if s.defect("PICK01"):
        loads[-1][0] = 0
    d["grip"] = bool(min(loads[-1]))
    s.check("PICK01", forces=loads[-3:], neighbour=False, item=item)
    rise = s.axis("height", 16, 60)
    z = [max(0, h - total / 20) for h in rise["readings"]]
    if s.defect("PICK02"):
        z[-1] = z[-2] - 2
    d["slots"][source] = "empty"
    d["payload"] = item
    d["z"] = z[-1]
    s.check("PICK02", jaw=rise["readings"], object_z=z, others=False, clearance=12)
    move = s.axis("arm", 80, 120, jam=s.defect("PICK03"))
    path = [[x, d["z"]] for x in move["readings"]]
    s.check(
        "PICK03",
        path=path,
        goal=[80, d["z"]],
        held=[d["grip"]] * len(path),
        tilt=[center] * len(path),
        bounds=[100, 30],
    )
    down = s.axis("height", 0, 50, jam=s.defect("PICK04"))
    d["z"] = d["height"]
    d["support"] = max(0, 1 - d["z"] / 2)
    s.check(
        "PICK04",
        point=[d["arm"], err],
        seat=[80, 0],
        tilt=center,
        load=d["support"],
        wall=not down["arrived"],
    )
    s.axis("closure", 0, 60)
    d["grip"] = False
    d["slots"][dest] = d.pop("payload")
    retreat = s.axis("arm", 0, 120)
    gaps = [80 - x for x in retreat["readings"][1:]]
    if s.defect("PICK05"):
        gaps[-1] = 0
    s.check(
        "PICK05",
        contact=[int(g <= 0) for g in gaps],
        distances=gaps,
        offsets=[err] * len(gaps),
    )
    if s.defect("PICK06"):
        d["slots"][dest] = "unknown"
    s.check(
        "PICK06",
        item=item,
        from_slot=source,
        to_slot=dest,
        spots=d["slots"],
        load=d["support"],
        grip=d["grip"],
    )
    t = s.tick
    x, y = 10, 20
    frames = [[t + j, x + s.r.uniform(-0.1, 0.1), y] for j in (1, 2)]
    if s.defect("ID07"):
        frames[-1][0] = t - 1
    s.check(
        "ID07",
        moved_at=t,
        frames=frames,
        location=[x, y],
        bounds=[100, 100],
        overlap=False,
    )
    d["custody"] = dest


def reader(s, release):
    """Local, idempotent instrument with independent completion and release clocks."""
    d = s.state
    item = d["slots"]["reader"]
    d.update(registry={}, access=False, gate=True, rotor=0, commands=0)
    action = s.order + "-read"
    request = [s.order, item, d["at"]]
    seen = {}
    for attempt in range(2):
        if action not in d["registry"]:
            d["registry"][action] = request
            d["commands"] += 1
        ack = [action, *d["registry"][action]]
        if s.defect("DEV01"):
            ack[-1] = "other"
        seen = s.check("DEV01", key=action, request=request, registry=seen, ack=ack)[
            "change"
        ]["registry"]
    stop, locks, access = [], [], []
    temperatures = []
    temp = 20 + s.r.uniform(-0.25, 0.25)
    for frame in range(10):
        temp += (20 - temp) * 0.3 + s.r.uniform(-0.03, 0.03)
        if not (s.defect("DEV04") and frame == 4):
            temperatures.append([frame, temp])
        if frame == 0 or frame == 4 or frame == 9:
            d["rotor"] = int(frame == 4 or (frame == 9 and s.defect("DEV05")))
            d["gate"] = frame < 9
            d["access"] = not d["gate"] and d["rotor"] == 0
            stop.append(int(d["rotor"] == 0))
            locks.append(int(d["gate"]))
            access.append(int(d["access"]))
        s.tick += 1
    s.check(
        "DEV04",
        samples=temperatures,
        setpoint=20,
        start=0,
        finish=9,
        max_step=1,
        band=0.5,
    )
    s.check(
        "DEV05",
        carrier=s.unit,
        approved=[s.unit],
        balanced=bool(d["support"]),
        locked=locks,
        stopped=stop,
        access=access,
    )
    assigned = {"first": item + "-a", "second": item + "-b"}
    actual = assigned.copy()
    if s.defect("DEV06"):
        actual["second"] = actual["first"]
    d["lineage"] = s.check("DEV06", source=item, assigned=assigned, outputs=actual)[
        "change"
    ]["lineage"]
    response = {k: round(s.r.uniform(0.1, 0.95), 4) for k in assigned.values()}
    raw = json.dumps(dict(item=item, action=action, readings=response), sort_keys=True)
    spec = ["optical", s.unit, "a.u.", list(response)]
    values = response.copy()
    if s.defect("DEV07"):
        values.pop(assigned["first"])
    file = s.check("DEV07", binding=spec, sample=spec, raw=raw, values=values)[
        "change"
    ]["file"]
    probe = [item, "reference", "a.u.", "r1"]
    s.check(
        "DEV08",
        request=probe,
        observed=probe,
        time=s.tick,
        now=s.tick + 1,
        value=sum(response.values()) / len(response),
        span=[0, 1],
        drift=0.3 if s.defect("DEV08") else 0.01,
    )
    d["device_result"] = [action, item, 1, "done", file, 10]
    if s.defect("DEV02"):
        d["device_result"][2] = 2
    done = s.check(
        "DEV02",
        key=action,
        item=item,
        version=1,
        events=[d["device_result"]],
        deadline=12,
    )["change"]
    times = s.command("poll", deadline=6, limit=4)["change"]["frames"]
    d["queries"] = []
    answers = []
    for clock in times:
        d["queries"].append(clock)
        granted = not s.defect("DEV03") and clock >= release
        answers.append([d["slots"]["reader"], granted, d["access"]])
        if granted:
            break
    d["released"] = s.check(
        "DEV03", item=item, done=done["result"] == file, frames=answers, budget=4
    )["change"]["retrieve"]
    return request, raw


def archive(s, request, raw):
    d = s.state
    evidence = [s.order, d["released"], "reader"]
    if s.defect("LOG02"):
        evidence[0] = "wrong"
    d["outbox"] = s.check(
        "LOG02", binding=request, completed=evidence, raw=raw, version="v1"
    )["change"]["outbox"]
    # The simulated receiving system has its own copy of the bytes and key.
    transported = raw.encode() + (b"?" if s.defect("LOG03") else b"")
    received = sha256(transported).hexdigest()
    stamp = [s.order, received, "record-" + s.serial]
    posted = {}
    for _ in range(2):
        posted = s.check("LOG03", outbox=d["outbox"], ack=stamp, posted=posted)[
            "change"
        ]["posted"]
    d.update(posted=posted, outbox={})
    receipts = {"return": d["returned"], "result": posted[s.order][-1], "pack": s.unit}
    pending = list(d["outbox"])
    if s.defect("LOG04"):
        pending.append("return")
    d["closed"] = s.check(
        "LOG04",
        order=s.order,
        required=list(receipts),
        receipts=receipts,
        pending=pending,
        closed=[],
    )["change"]["closed"]
    d["locks"] = dict.fromkeys(d["locks"], "free")


def room(s, release=3):
    d = s.state
    home = issue(s)
    cabinet = s.r.randrange(200, 280)
    reader_x = s.r.randrange(410, 480)
    travel(s, "cabinet", cabinet)
    door(s, True)
    shuttle(s, True)
    transfer(s, "window", "nest")
    door(s, False)
    travel(s, "reader", reader_x)
    transfer(s, "nest", "reader")
    request, raw = reader(s, release)
    transfer(s, "reader", "nest")
    travel(s, "cabinet", cabinet)
    door(s, True)
    transfer(s, "nest", "window")
    shuttle(s, False)
    door(s, False)
    d["cover"] = True
    s.check(
        "NAV03",
        joints=[d["arm"]],
        home=[0],
        load="seated",
        cover=d["cover"],
        latch=d["door_lock"],
        drip=False,
    )
    leave(s)
    ownership = d["locks"] if not s.defect("LOG01") else {}
    result = s.check(
        "LOG01",
        item=s.item,
        home=home,
        observed=[d["inventory"][home], home],
        order=s.order,
        locks=ownership,
        supported=d["level"] == int(home[1:]),
        withdrawn=d["arm"] == 0,
    )["change"]
    d.update(result, custody=home)
    archive(s, request, raw)
