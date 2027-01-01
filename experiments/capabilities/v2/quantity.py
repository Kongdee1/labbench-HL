"""Purely numerical transducer and bookkeeping model. No instrument or bio protocol."""

from .station import fingerprint


def calibrate(s):
    d = s.state
    combo = [s.unit, "axis", "digital", s.lot, "virtual"]
    reference = s.check(
        "CAL01",
        tool=s.unit,
        channel=combo[1],
        tip=combo[2],
        lot=s.lot,
        condition=combo[-1],
        span=[90, 540],
        certified=[] if s.defect("CAL01") else [combo],
    )
    d["binding"] = reference["change"]["bound"]
    slope = s.r.uniform(4.86, 5.14)
    offset = s.r.uniform(-0.12, 0.12)
    rho = 0.998
    points = []
    base = s.r.uniform(10, 30)
    for k in (20, 60, 100, 40, 80):
        d["dial"] = k
        start = [base + s.r.uniform(-0.01, 0.01) for _ in range(6)]
        correction = 0.03
        end = [
            v + (slope * k + offset) * rho - correction + s.r.uniform(-0.03, 0.03)
            for v in start
        ]
        if s.defect("CAL02"):
            end[-1] += 0.5
        net = s.check(
            "CAL02",
            before=start,
            after=end,
            correction_mg=correction,
            ref=s.order,
            isolated=True,
        )
        calibrated = s.check(
            "CAL03",
            net_mg=net["value"],
            rho=0 if s.defect("CAL03") else rho,
            u_mass=0.03,
            u_rho=0.001,
            temperature=20,
            source="virtual-reference",
        )
        points.append([k, calibrated["value"]])
    if s.defect("CAL04"):
        points[-1][1] += 3
    approved = s.check(
        "CAL04",
        points=points[:3],
        checks=points[3:],
        combo=d["binding"],
        version=fingerprint(points)[:16],
        now=0,
        expires=100,
        approved=True,
    )
    d["curve"] = approved["change"]["curve"]
    d["dial"] = 0
    d["balance_connected"] = False
    return slope, offset


def mount(s):
    d = s.state
    d["box"] = "case-" + s.serial
    d["holes"] = ["spent"] * s.r.randint(1, 9) + ["new"]
    s.r.shuffle(d["holes"])
    s.axis("box_x", 100, 90)
    bundle = s.check(
        "TIP01",
        request=d["box"],
        scan=d["box"],
        lot=s.lot,
        observed_lot="other" if s.defect("TIP01") else s.lot,
        orientation=0,
        holes=d["holes"],
        size=len(d["holes"]),
    )["change"]
    d["reservations"] = {
        str(i): "other"
        for i, v in enumerate(d["holes"])
        if v == "spent" or s.defect("TIP02")
    }
    claim = s.check(
        "TIP02",
        box=bundle["box"],
        holes=bundle["holes"],
        claims=d["reservations"],
        order=s.order,
    )["change"]
    k = claim["hole"]
    d.update(hole=k, reservations=claim["claims"])
    before = d["holes"][:]
    pressed = s.axis("press", 4, 18, jam=s.defect("TIP03"))
    d["attached"] = pressed["arrived"]
    if d["attached"]:
        d["holes"][k] = "spent"
    s.check(
        "TIP03",
        hole=k,
        owner=d["reservations"][str(k)],
        order=s.order,
        prior=before,
        after=d["holes"],
        tool=s.unit,
        compatible=[d["curve"]["combo"][0]],
        present=[int(d["attached"])] * 2,
        lot=d["curve"]["combo"][3],
        scan=bundle["lot"],
    )


def collect(s):
    d = s.state
    d["bin"] = []
    s.axis("press", 0, 20)
    if d["attached"] and not s.defect("TIP04"):
        d["bin"].append(d["hole"])
    d["attached"] = False
    spent = [i for i, v in enumerate(d["holes"]) if v == "spent"]
    dropped = s.check(
        "TIP04",
        hole=d["hole"],
        spent=spent,
        present=[int(d["attached"])] * 2,
        bin_before=0,
        bin_after=len(d["bin"]),
        receipt=s.order if d["bin"] else "unknown",
        action=s.order,
    )
    d["collected"] = dropped["change"]["recorded"]
    waste = [
        ["solid_count", "solid_count", len(d["bin"])],
        ["liquid_ul", "liquid_ul", d["flush_ul"]],
    ]
    if s.defect("TIP06"):
        waste[0][1] = "liquid_ul"
    d["bins"] = s.check(
        "TIP06", bins={"solid_count": 1, "liquid_ul": 100}, events=waste
    )["change"]["remaining"]
    units = {
        d["box"]: "empty-box" if "new" not in d["holes"] else "occupied",
        "bin": "full-bin" if d["bins"]["solid_count"] == 0 else "available",
    }
    destinations = {d["box"]: "return", "bin": "solids"}
    sealed = {k: True for k in units}
    s.axis("box_x", 0, 90)
    received = destinations.copy()
    if s.defect("TIP05"):
        received["bin"] = "unknown"
    d["retired"] = s.check(
        "TIP05", packages=units, receiving=destinations, seals=sealed, ack=received
    )["change"]["retired"]
    blank = s.r.uniform(0, 0.02)
    marker = 0.5
    for _ in range(3):
        marker *= 0.5
    d["reusable"] = s.check(
        "TIP07",
        part=s.unit,
        history=[s.lot],
        assay=s.unit,
        limit=0.5,
        lod=0.6 if s.defect("TIP07") else 0.1,
        residue=marker + blank,
        blank=blank,
        scope=[s.lot],
    )["change"]["cleared"]


def ledger(s):
    # Independent conservation test on virtual counters only. These are not
    # measurements from the primary volume task.
    d = s.state
    accounts = {
        "reservoir": 300.0,
        "L": 0.0,
        "R": 0.0,
        "pool": 0.0,
        "sink": 0.0,
        "supply": 100.0,
    }
    d["accounts"] = accounts
    d["transactions"] = []

    def book(src, dst, v):
        if v <= 0 or accounts[src] < v or src == dst:
            raise ValueError("invalid transaction")
        key = f"{s.order}/{len(d['transactions'])}"
        accounts[src] -= v
        accounts[dst] += v
        d["transactions"].append([key, src, dst, v])
        s.tick += 1
        return key

    targets = {"L": s.r.randrange(10, 30), "R": s.r.randrange(15, 25)}
    entries = []
    for k, n in targets.items():
        where = "L" if s.defect("VOL08") else k
        entries.append([book("reservoir", where, n), where, n])
    split = s.check(
        "VOL08", source="reservoir", targets=targets, events=entries, tolerance=0.1
    )
    sources = split["change"]["allocations"]
    received = []
    for k, v in sources.items():
        received.append([book(k, "pool", v), "unknown" if s.defect("VOL09") else k, v])
    merge = s.check(
        "VOL09", receiver="pool", sources=sources, events=received, tolerance=0.1
    )
    before = accounts["pool"]
    removed = merge["value"] / 4
    book("pool", "sink", removed)
    intermediate = accounts["pool"]
    added = removed + 1
    d["valve"] = True
    book("supply", "pool", added)
    d["valve"] = s.defect("VOL11")
    event = d["transactions"][-1]
    s.check(
        "VOL11",
        port="service",
        source="supply",
        receiver="pool",
        offset=s.r.uniform(-0.2, 0.2),
        record=["service", *event[1:]],
        closed=not d["valve"],
        collision=False,
    )
    s.check(
        "VOL10",
        before=before,
        removed=removed,
        after_out=intermediate,
        added=added,
        after_in=accounts["pool"],
        route=["sink", "supply"],
        receipts=["sink", "wrong" if s.defect("VOL10") else event[1]],
    )
    # Synthetic bidirectional tool counters. Compare both directions per action.
    logs = []
    for i in range(3):
        volume = 5 + i
        book("pool", "L", volume)
        book("L", "pool", volume)
        logs.append(
            [
                d["transactions"][-1][0],
                s.unit,
                volume,
                volume,
                int(s.defect("MIX05") and i == 1),
            ]
        )
    s.check("MIX05", tool=s.unit, records=logs, cycles=3)


def volume(s, multiplier=1, target=200):
    d = s.state
    bad = s.defect
    slope, offset = calibrate(s)
    d.update(
        start_ul=25,
        source_ul=750,
        receiver_ul=25,
        flush_ul=s.r.randint(2, 10),
        retained_ul=0,
        flight_ul=0,
        loss_ul=0,
    )
    job = s.check(
        "VOL01",
        source="source",
        destination="recipient",
        well=s.item,
        amount=target / 1000,
        tolerance=0.002,
        unit="mg" if bad("VOL01") else "mL",
    )
    d.update(target_ul=job["value"], well=job["change"]["well"])
    plan = s.check(
        "VOL02",
        curves=[d["curve"]],
        combination=d["binding"],
        now=101 if bad("VOL02") else 1,
        amounts=[d["target_ul"]],
    )["change"]
    mount(s)
    height = d["source_ul"] / 50
    s.check(
        "VOL03",
        level=[height, height + s.r.uniform(-0.05, 0.05)],
        area=50,
        dead_ul=10,
        capacity_ul=100 if bad("VOL03") else 500,
        occupied_ul=d["start_ul"],
        amount_ul=d["target_ul"],
    )
    tick = plan["ticks"][0]
    stroke = s.axis("dial", tick, 130)
    x = s.r.uniform(0.28, 0.87)
    response = [x + s.r.uniform(-0.01, 0.01) for _ in stroke["readings"]]
    if bad("VOL04"):
        response[-1] = 1.05
    loaded = s.check(
        "VOL04",
        ticks=tick,
        position=stroke["readings"],
        response=response,
        mounted=d["attached"],
    )["change"]
    # Two noisy channels from the same latent compliance. Neither worker
    # observes the latent setting or any actual balance, retention or volume.
    relaxation = [0.35 * multiplier + s.r.uniform(-0.025, 0.025) for _ in range(5)]
    corr = s.command("compensate", response=loaded["signal"], relaxation=relaxation)
    d["factor"] = corr["value"]
    d["response"] = loaded["signal"]
    d["relaxation"] = relaxation
    # Apply the correction to the simulated virtual drive before travelling.
    aimed = loaded["stroke"] + d["factor"] * (loaded["signal"] - 0.2)
    if not (20 <= aimed <= 100):
        raise ValueError("virtual dial outside approved span")
    s.axis("dial", aimed, 130)
    d["flight_ul"] = slope * d["dial"] + offset
    d["source_ul"] -= d["flight_ul"]
    transfer = s.axis("shuttle", 40, 100)
    if bad("VOL05"):
        d["loss_ul"] = 1
        d["flight_ul"] -= 1
    transit = s.check(
        "VOL05",
        destination=job["change"]["route"][1],
        observed="recipient",
        signal=[response[-1], response[-1] - 0.018],
        drip=d["loss_ul"] > 0,
        travel=transfer["readings"][-1],
    )["change"]
    command = s.check(
        "VOL06",
        ticks=loaded["stroke"],
        curve=plan["curve"],
        now=2,
        signal=loaded["signal"],
        receiver=transit["at"],
        scan="other" if bad("VOL06") else "recipient",
        air_gap=False,
        factor=corr["value"],
    )
    if abs(command["value"] - d["dial"]) > 1e-8:
        raise ValueError("stroke mismatch")
    d["estimated_ul"] = command["change"]["estimated_ul"]
    # Evaluator ledger. A wrong physical destination cannot be fixed in software.
    hold = multiplier * ((x - 0.2) * s.r.uniform(3.5, 5.5) + s.r.uniform(0.05, 0.35))
    d["retained_ul"] = hold
    dispensed = d["flight_ul"] - hold
    d["flight_ul"] = 0
    d["wrong_ul"] = dispensed if bad("VOL07") else 0
    d["receiver_ul"] += dispensed - d["wrong_ul"]
    s.axis("dial", 0, 130)
    collect(s)
    d["error_ul"] = d["receiver_ul"] - d["start_ul"] - d["target_ul"]
    s.check(
        "VOL07",
        destination=d["well"],
        actual="wrong" if d["wrong_ul"] else s.item,
        initial_ul=d["start_ul"],
        final_ul=d["receiver_ul"],
        target_ul=d["target_ul"],
        tolerance_ul=job["change"]["tolerance_ul"],
        loss_ul=d["loss_ul"],
        residual_ul=d["retained_ul"],
        in_flight_ul=d["flight_ul"],
        debited_ul=750 - d["source_ul"],
        disposed=d["collected"] == s.order,
        violation=False,
    )
    ledger(s)
