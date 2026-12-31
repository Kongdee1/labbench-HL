"""Independent replay of observed records. No controller imports or success labels."""

from statistics import median

# Fixed before the public draw. A claimed receipt does not prove a delivery.
SEQUENCE = (
    "identify",
    "place",
    "tare",
    "open",
    "screen",
    "dispense",
    "weigh",
    "close",
    "permit",
    "move",
    "receive",
    "archive",
)


def readings(e, item, target):
    packets = e["packets"]
    if len(packets) != 2 or {p["channel"] for p in packets} != {0, 1}:
        return False
    for p in packets:
        if (
            p["item"] != item
            or p["contact"]
            or p["overload"]
            or not p["tare_clear"]
            or not 0 <= p["age_s"] <= 0.25
        ):
            return False
        for key in ("tare", "reference", "gross"):
            series = p[key][-8:]
            if (
                len(series) != 8
                or not all(0 < x <= 220000 for x in series)
                or max(series) - min(series) > 2
            ):
                return False
        tare = median(p["tare"][-8:])
        if abs(tare - 52000) > 1 or abs(median(p["reference"][-8:]) - tare - 10000) > 2:
            return False
        if (
            abs(median(p["gross"][-8:]) - tare - target)
            > max(0.1, 0.002 * target) + 1e-7
        ):
            return False
    return True


def audit(row):
    try:
        return inspect(row)
    except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError):
        return ["invalid_record"]


def inspect(row):
    log = row["log"]
    errors = []

    def test(condition, key):
        if not condition and key not in errors:
            errors.append(key)

    names = ["reserve", "dock"] + list(SEQUENCE) * 3 + ["close_order"]
    test([e["action"] for e in log] == names, "sequence")
    test(len(log) == len(names) and row["seconds"] == log[-1]["t"] <= 720, "time")
    test(all(0 <= a["t"] < b["t"] for a, b in zip(log, log[1:])), "clock")
    test(all(e["ok"] for e in log), "stopped")
    pin = log[1]["pin"]
    test(
        0 < pin["attempts"] <= 25
        and pin["peak_z_n"] <= 15
        and pin["seconds"] <= 30
        and pin["error_at_hold"] <= 1
        and pin["reason"] == "ok",
        "pin",
    )
    ids = [f'B{row["seed"]}-{i}' for i in range(3)]
    test(row["history"] == ids, "history")
    clock = 0
    reservoir = 90000
    tips = 0
    for i, item in enumerate(ids):
        events = log[2 + 12 * i : 14 + 12 * i]
        test(all(e["i"] == i for e in events), "index")
        e = {a["action"]: a for a in events}
        test(
            all(
                e[k]["cup"] == item
                for k in ("identify", "dispense", "archive", "receive")
            ),
            "identity",
        )
        test(
            e["identify"]["source"] == row["group"] and e["receive"]["slot"] == i,
            "destination",
        )
        target = 1000 if i == 1 and row["group"] == "water" else 500
        tol = target * 0.002
        for stage, want in (("place", 0), ("move", target)):
            leg = e[stage]["leg"]
            test(leg["from_s"] == clock and clock < leg["to_s"], "continuity")
            clock = leg["to_s"]
            test(leg["dest"] == ("seat6" if stage == "place" else f"seat{i+3}"), "seat")
            test(
                leg["stable_s"] >= 0.30
                and leg["error_mm"] <= 3
                and leg["high_mm"] > 300
                and leg["tilt_deg"] <= 5
                and leg["peak_N"] <= 6.0001,
                "motion",
            )
            test(abs(leg["retained_mg"] - want) <= tol, "payload")
        test(e["open"]["lid"]["angle"] >= 90 and not e["open"]["lid"]["latch"], "open")
        test(
            e["close"]["lid"]["latch"] and abs(e["close"]["lid"]["angle"]) <= 1, "latch"
        )
        test(e["permit"]["rack_clear"] and not e["permit"]["high_level"], "permit")
        test(e["move"]["leg"]["clearance_mm"] > 0, "slosh")
        c = e["screen"]["clean"]
        proof = c["samples"][-1]["report"]
        test(
            c["remaining_mg"] == 0
            and proof["id"] == e["dispense"]["path"]
            and proof["certified"]
            and abs(proof["standard"] - 0.04) <= 0.004
            and abs(proof["blank"]) <= 0.003
            and not proof["used"]
            and len(proof["readings"]) == 3
            and median(proof["readings"]) - proof["blank"] < 0.01,
            "residue",
        )
        test(
            readings(e["tare"], item, 0)
            and readings(e["weigh"], item, target)
            and readings(e["receive"], item, target),
            "readings",
        )
        for p, q in zip(e["tare"]["packets"], e["weigh"]["packets"]):
            test(p["tare"] == q["tare"], "tare")
        d = e["dispense"]
        m = d["motion"]
        test(
            m["frames"] > 0
            and m["peak_mm"] <= 0.05
            and m["peak_deg"] <= 0.1
            and m["speed_fraction"] <= 1,
            "geometry",
        )
        case = d["case"]
        test(
            case["rho"] == (0.9982 if row["group"] == "water" else 1.26)
            and case["pd"] == (row["group"] == "glycerolPD"),
            "material",
        )
        trace = case["events"]
        test(
            trace[0]["kind"] == "zero"
            and trace[-1]["xyz"] == trace[0]["xyz"] == [223, 113, 167],
            "handshake",
        )
        test(case["startTips"] == tips, "inventory")
        dosed = compared = 0
        fresh = False
        for point in trace:
            kind = point["kind"]
            if kind == "fit":
                tips += 1
                test(not fresh and point["phase"][2] == tips, "reused")
                fresh = True
            if kind == "eject":
                test(fresh, "ejection")
                fresh = False
            if kind == "sample":
                test(fresh and point["xyz"][:2] == [48, 158], "source")
            if kind == "dose":
                dosed += 1
                test(fresh and point["xyz"][:2] == [223, 113], "wrong_cup")
            if kind == "compare":
                compared += 1
                test(abs(point["delta"]) <= 1.6, "dual")
            test(
                abs(sum(point["mg"]) - case["initial"]) <= 0.001
                and min(point["mg"]) >= -0.001,
                "conservation",
            )
            test(point["mg"][4] == 0 and not point["foreign"], "loss")
        last = trace[-1]
        test(
            0 < dosed == compared == case["doses"]
            and not fresh
            and last["phase"] == [False, False, tips]
            and last["mg"][1] == last["mg"][5] == 0
            and trace[-2]["kind"] == "finish",
            "in_transit",
        )
        reservoir -= case["initial"] - last["mg"][0]
        test(abs(d["source_left"] - reservoir) <= 0.001 and reservoir >= 0, "stock")
        test(
            abs(last["mg"][2] - target) <= tol and abs(last["read"] - target) <= tol,
            "delivery",
        )
        receipt = e["receive"]
        test(
            receipt["lost_mg"] == 0
            and abs(last["mg"][2] - receipt["net_mg"]) <= 0.001
            and abs(receipt["net_mg"] - e["move"]["leg"]["retained_mg"]) <= 0.001,
            "arrival",
        )
    return errors
