"""Dry kinematic and contact surrogates. Forces in N, torques in N m."""

import math
import json
from statistics import mean


def tooling(s):
    d = s.state
    bad = s.defect
    old, new = "flat-" + s.serial, "probe-" + s.serial
    d.update(wrist=old, slots={"flat": "empty", "probe": new}, locked=True)
    free = d["slots"]["flat"] == "empty"
    approach = s.axis("changer", 15, 40, jam=bad("DOCK04"))
    support = s.tick if approach["arrived"] else 0
    if support:
        d["slots"]["flat"] = d["wrist"]
        d.update(wrist="empty", locked=False)
        s.tick += 3
    s.check(
        "DOCK04",
        tool=old,
        slot="flat",
        free=free,
        support_at=support,
        unlock_at=s.tick,
        scan=d["slots"]["flat"],
        wrist=d["wrist"],
    )
    s.axis("changer", 35, 45)
    d["wrist"] = d["slots"]["probe"]
    d["slots"]["probe"] = "empty"
    d["locked"] = not bad("DOCK05")
    s.check(
        "DOCK05",
        request=[new, s.lot],
        observed=[d["wrist"], s.lot],
        lock=[int(d["locked"])] * 2,
        version="tcp-1",
    )
    tip = [d["changer"] + 2, 12 + s.r.uniform(-0.08, 0.08)]
    if bad("DOCK06"):
        tip[1] += 0.5
    d["tcp"] = s.check(
        "DOCK06",
        wrist=[d["changer"], 0],
        tip=tip,
        nominal=[2, 12],
        calibration="tcp-1",
        current="tcp-1",
    )["change"]["offset"]
    # Bench fixture accepts radial offsets <=2 mm. No per-axis substitution.
    centre = [s.r.uniform(-1.25, 1.25) for _ in range(2)]
    observations = [[v + s.r.uniform(-0.025, 0.025) for v in centre] for _ in range(3)]
    observations[0][0] += 1.6
    if bad("DOCK01"):
        observations[1][1] -= 1.5
    pose = s.check("DOCK01", reads=observations, reference=[0, 0])["change"]["center"]
    for axis, value in zip(("align_x", "align_y"), pose):
        s.axis(axis, value, 20)
    residual = math.dist(centre, [d["align_x"], d["align_y"]])
    d["probe_depth"] = -2
    inserted = s.axis("probe_depth", 10, 35, jam=bad("DOCK02"))
    depth = inserted["readings"] + [d["probe_depth"]] * 6
    forces = [max(0, x - 9.8) * 6 + residual for x in depth]
    if not inserted["arrived"]:
        forces[-1] = inserted["forces"][-1]
    s.check("DOCK02", depth=depth, force=forces, dt=0.02, goal=10, wall=residual > 0.15)
    back = s.axis("probe_depth", -3, 30, jam=bad("DOCK03"))
    resistance = [f if z > 0 else 0 for z, f in zip(back["readings"], back["forces"])]
    s.check("DOCK03", depth=back["readings"], force=resistance, retreat=d["locked"])
    stack = ["base", s.unit]
    other = ["cradle"]
    d.update(stack=stack, other=other)
    s.axis("stack_z", 24, 60)
    picked = stack[-1]
    left = stack[:-2] if bad("PICK08") else stack[:-1]
    result = s.check(
        "PICK08",
        stack=stack,
        target=other,
        item=picked,
        other_layers=left,
        heights={"cradle": 10, picked: 14},
        max_height=36,
        tilt=residual,
    )
    d.update(stack=result["change"]["source"], other=result["change"]["destination"])
    s.axis("stack_z", 0, 60)
    hinge(s, True)
    hinge(s, False)
    # Independent top cover. A misplaced piece remains at its observed location.
    d["lid_at"] = "plate"
    scans = []
    seats = []
    offsets = []
    for seat, pos in [("buffer", 32), ("plate", 0)]:
        s.axis("lid_x", pos, 55)
        d["lid_at"] = seat
        scans.append(s.unit)
        seats.append(d["lid_at"])
        offsets.append(d["lid_x"] - pos + s.r.uniform(-0.08, 0.08))
    if bad("OPEN07"):
        offsets[-1] += 0.8
    s.check("OPEN07", lid=s.unit, scans=scans, offsets=offsets, seats=seats)
    angles, torques = [], []
    pitch = s.r.uniform(0.6, 1.2)
    d["thread_deg"] = 0
    for destination in (-210, 0):
        while d["thread_deg"] != destination:
            delta = max(-15, min(15, destination - d["thread_deg"]))
            effort = 0.08 + 0.01 * pitch + 0.1 * (d["thread_deg"] + delta == 0)
            if bad("OPEN08") and d["thread_deg"] <= -60:
                effort += 0.4
            torques.append(effort)
            if effort <= 0.4:
                d["thread_deg"] += delta
            angles.append(d["thread_deg"])
            d["thread_mm"] = -pitch * d["thread_deg"] / 360
            s.tick += 1
            if effort > 0.4:
                break
        if torques[-1] > 0.4:
            break
    s.check(
        "OPEN08",
        cap=s.item,
        scan=s.item,
        angle=angles,
        torque=torques,
        aligned=abs(d["thread_mm"]) < 0.1,
    )
    region = list(range(s.r.randint(10, 18)))
    d["film"] = []
    for cell in region:
        d["film"].append(cell)
        s.tick += 1
    applied = d["film"][:]
    while d["film"] and not (bad("OPEN09") and len(d["film"]) == 1):
        d["film"].pop()
        s.tick += 1
    d["film_bin"] = [s.lot] if not d["film"] else []
    s.check(
        "OPEN09",
        region=region,
        covered=applied,
        after=d["film"],
        film=s.lot,
        receipt=next(iter(d["film_bin"]), "absent"),
    )


def hinge(s, opening):
    d = s.state
    code = "OPEN05" if opening else "OPEN06"
    stiffness = s.r.uniform(0.8, 1.1)
    d.setdefault("angle", 0)
    target = 105 if opening else 0
    direction = 1 if opening else -1
    forces = []
    angles = []
    # Quasi-static spring and detent. Stop before applying an excessive command.
    for _ in range(40):
        required = (
            1.6
            + stiffness * math.sin(math.radians(d["angle"]))
            + 0.5 * (d["angle"] < 10)
        )
        if opening and s.defect(code):
            required += 5
        if required > 6:
            break
        d["angle"] += direction * min(5, abs(target - d["angle"]))
        s.tick += 1
        forces.append(required)
        angles.append(d["angle"])
        if d["angle"] == target:
            break
    d["hinge_latched"] = d["angle"] == target and not s.defect(code)
    for _ in range(3):
        if not d["hinge_latched"]:
            d["angle"] += 0.25 * (45 - d["angle"])
        forces.append(0)
        angles.append(d["angle"])
    d["peak_" + code] = max(forces)
    if opening:
        s.check(code, angles=angles, force=forces, retracted=True)
    else:
        s.check(code, angles=angles, force=forces, latch=d["hinge_latched"])


def granular(s):
    d = s.state
    bad = s.defect
    tare = s.r.uniform(12, 40)

    def weigh(m):
        return [tare + m + s.r.uniform(-0.02, 0.02) for _ in range(6)]

    d.update(stock_mg=200, head_mg=0, cup_mg=0)
    zero = s.check(
        "MASS01",
        tare=weigh(0),
        standard=weigh(100 + int(bad("MASS01"))),
        certified_mg=100,
        capacity=300,
    )["change"]["tare"]
    target = s.r.randrange(15, 50)
    before = d["stock_mg"]
    for _ in range(target + 4):
        if bad("MASS04") and d["head_mg"] > 2:
            break
        d["stock_mg"] -= 1
        d["head_mg"] += 1
        s.tick += 1
    load = s.check(
        "MASS04", before=before, after=d["stock_mg"], load=d["head_mg"], minimum=target
    )["value"]
    pulses = []
    for _ in range(16):
        if d["cup_mg"] >= target:
            break
        dose = min(5, d["head_mg"], target - d["cup_mg"])
        if bad("MASS05"):
            dose = 0
        pulses.append(dose)
        s.tick += 1
        if dose <= 0:
            break
        d["head_mg"] -= dose
        d["cup_mg"] += dose
    s.check(
        "MASS05",
        load=load,
        goal=target,
        tolerance=0.25,
        pulses=pulses,
        limit=16,
        net=d["cup_mg"],
    )
    samples = weigh(d["cup_mg"])
    if bad("MASS02"):
        samples[-1] += 1
    measured = s.check(
        "MASS02", tare=zero, series=samples, time_s=s.tick / 50, contact=False
    )["value"]
    s.check(
        "MASS03",
        receiver=s.unit,
        observed=s.unit,
        net=measured,
        independent=d["cup_mg"] + s.r.uniform(-0.04, 0.04),
        reference_bias=0.5 if bad("MASS03") else mean(weigh(0)) - zero,
        target=target,
        tolerance=0.25,
    )
    d["target_mg"] = target
    # Virtual colour field only. Local conservative exchanges across eight cells.
    field = [2.0] * 4 + [0.0] * 4
    initial = sum(field)

    def spread(strength):
        nonlocal field
        if not bad("MIX06"):
            field = [
                v + strength * (field[i - 1] + field[(i + 1) % len(field)] - 2 * v)
                for i, v in enumerate(field)
            ]
        s.tick += 1

    phase = [0.0]
    drive = [0.0]
    for i in range(1, 25):
        drive.append(i * 15)
        phase.append(
            phase[-1] + (0 if bad("MIX01") else (drive[-1] - phase[-1]) * 0.85)
        )
        spread(0.09)
    d.update(angle=phase[-1], field=field)
    s.check(
        "MIX01",
        phase=phase,
        drive=drive,
        clearance=[10 - abs(math.cos(math.radians(a))) for a in phase],
    )
    target_path = []
    path = []
    for i in range(32):
        theta = math.tau * i / 32
        requested = [4 * math.cos(theta), 4 * math.sin(theta)]
        target_path.append(requested)
        previous = path[-1] if path else requested
        path.append(
            [
                x + (y - x) * (0.25 if bad("MIX02") else 0.9)
                for x, y in zip(previous, requested)
            ]
        )
        spread(0.09)
    d.update(xy=path[-1], field=field)
    s.check("MIX02", path=path, target=target_path, slip=False)
    turns = [20 * math.sin(i / 4) for i in range(32)]
    actual = [0.0]
    for q in turns[1:]:
        actual.append(actual[-1] + 0.85 * (q - actual[-1]))
        spread(0.10)
    latches = [1] * len(actual)
    if bad("MIX03"):
        latches[len(latches) // 2] = 0
    d.update(roll=actual[-1], field=field)
    s.check("MIX03", angles=actual, requested=turns, latches=latches)
    offsets = [0.08 * math.sin(i / 1.6) for i in range(18)]
    forces = [4 * (0.4 - x) for x in offsets]
    if bad("MIX04"):
        forces[4] = 0
    for f in forces:
        spread(0.04 * f)
    d["field"] = field
    s.check("MIX04", force=forces, offset=offsets, dt=0.02)
    zones = {str(i): c for i, c in enumerate(field)}
    s.check(
        "MIX06",
        regions=list(zones),
        observations=zones,
        start=initial,
        end=round(sum(field), 8),
        blank=0,
        reference=1,
    )
    d["proportions"] = s.check(
        "MIX07",
        components={"mark": initial, "base": 24},
        reference={"mark": 0.25, "base": 0.75}
        if not bad("MIX07")
        else {"mark": 0.5, "base": 0.5},
        uniform="MIX06" in s.trusted,
    )["change"]["fractions"]


def recovery(s):
    """A jam, an uncertain device receipt and a supervisor-approved recovery."""
    d = s.state
    bad = s.defect
    path = s.axis("gate", 50, 100, jam=True)
    observations = [
        ["gate", f, y - x, not bad("ERR05")]
        for x, y, f in zip(path["readings"], path["readings"][1:], path["forces"][1:])
    ]
    stopped = s.check("ERR05", samples=observations, limit=6)["change"]
    checkpoint = dict(
        station=s.unit, item=s.item, support=True, occupancy="nest", lock=True
    )
    owners = {s.unit: s.order, "lane": s.order}
    recorded = [[0, not bad("ERR01")], [s.tick, False]]
    d["brake"] = stopped["halt"]
    lock = s.check(
        "ERR01",
        affected=[s.unit, "lane"],
        owners=owners,
        history=recorded,
        reason=stopped["first"],
    )["change"]
    d.update(
        frozen=lock["frozen"],
        owners=lock["owners"],
        failed=["gate"],
        observations=checkpoint,
    )
    graph = {s.unit: ["lane"], "lane": ["tray"], "tray": [s.unit], "remote": []}
    if bad("ERR04"):
        graph["lane"].append("unmapped")
    isolate = s.check(
        "ERR04",
        spill=s.unit,
        adjacency=graph,
        inventory={s.unit: [s.item], "lane": [], "tray": [s.lot], "remote": ["other"]},
    )["change"]
    d.update(isolate)
    # Deliberate restart with only persisted checkpoint and service history.
    saved = json.dumps(
        dict(checkpoint=d["observations"], pending=s.order, owners=owners, epoch=s.tick)
    )
    s.tick += 5
    recovered = json.loads(saved)
    current = dict(
        station=s.unit,
        item=s.item,
        support=True,
        occupancy="nest",
        lock=not bad("ERR02"),
    )
    fresh = s.check(
        "ERR02",
        checkpoint=recovered["checkpoint"],
        observed=current,
        frozen=bool(d["frozen"]),
        epoch=recovered["epoch"],
        seen=s.tick,
    )["change"]
    journal = {}
    events = [] if bad("ERR03") else [[s.order, s.item, s.unit]]
    for _ in range(2):
        repaired = s.check(
            "ERR03",
            key=recovered["pending"],
            item=current["item"],
            events=events,
            known=journal,
        )["change"]
        journal = repaired["log"]
    d.update(journal=journal, reissued=repaired["reissue"])
    states = {"gate": "failed", "receipt": "done", "review": "pending"}
    remaining = s.check(
        "ERR06",
        states=states,
        approved=True,
        expires=s.tick + (-1 if bad("ERR06") else 12),
        now=s.tick,
        reconciled=fresh["reconciled"],
    )
    d.update(remaining["change"])
    # Queue only. Jammed resources stay isolated. There is no automatic unjam.
