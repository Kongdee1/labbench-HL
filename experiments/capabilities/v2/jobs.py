"""Dispatch and end-state checks independent of the controller responses."""

import csv
from hashlib import sha256
from math import isclose
from .station import Bench, Stopped, ROOT, fingerprint
from .mechanisms import granular, tooling, recovery
from .room import room
from .quantity import volume

LABELS = {
    "room": "空件跨站往返",
    "tooling": "工具与空载具",
    "volume": "虚拟体积与耗材",
    "granular": "称量与色标",
    "recovery": "故障隔离与重启",
}
TABLE = ROOT / "docs/capabilities/actions.csv"


def catalog():
    with TABLE.open(encoding="utf-8-sig") as f:
        return {r["id"]: r["action"] for r in csv.DictReader(f)}


def route(code):
    family = code[:-2]
    if family in ("CAL", "VOL", "TIP") or code == "MIX05":
        return "volume"
    if family in ("MASS", "MIX"):
        return "granular"
    if family == "ERR":
        return "recovery"
    if (
        family == "DOCK"
        or code == "PICK08"
        or (family == "OPEN" and int(code[-2:]) > 4)
    ):
        return "tooling"
    if family in ("PLAN", "NAV", "ID", "PICK", "STORE", "OPEN", "DEV", "LOG"):
        return "room"
    raise ValueError(code)


ACTIONS = {key: route(key) for key in catalog()}
DOMAINS = {
    name: [key for key, target in ACTIONS.items() if target == name] for name in LABELS
}


def verify(s, settings):
    """No fixture-derived 'ok' values. Compare physical ledgers and independent events."""
    d = s.state
    events = s.trace
    if d["held"] or set(s.trusted) != set(DOMAINS[s.job]):
        return False
    if any(e["index"] != i or "change" not in e["out"] for i, e in enumerate(events)):
        return False
    if s.job == "room":
        stamps = d["posted"]
        transfers = [e["out"]["change"]["owner"] for e in events if e["id"] == "PICK06"]
        raw = next(e["inputs"]["raw"] for e in events if e["id"] == "DEV07")
        return all(
            [
                transfers == ["nest", "reader", "nest", "window"],
                list(d["inventory"].values()).count(s.item) == 1
                and d["inventory"][d["home"]] == s.item,
                d["returned"] == s.item and set(d["slots"].values()) == {"empty"},
                d["door_lock"]
                and d["door"] == 0
                and d["drawer"] == 0
                and d["feed"] == 0,
                d["closed"] == [s.order] and not d["outbox"] and d["commands"] == 1,
                len(d["registry"]) == len(stamps) == 1
                and stamps[s.order][0] == sha256(raw.encode()).hexdigest(),
                len(d["queries"]) <= 4
                and settings.get("release", 3) <= d["queries"][-1] <= 6,
                set(d["locks"].values()) == {"free"}
                and not d["grip"]
                and d["braked"]
                and not d["locked"],
            ]
        )
    if s.job == "tooling":
        return all(
            [
                d["slots"] == {"flat": "flat-" + s.serial, "probe": "empty"},
                d["locked"] and d["wrist"] == "probe-" + s.serial,
                d["probe_depth"] < 0 and d["angle"] == 0 and d["hinge_latched"],
                d["thread_mm"] == 0,
                max(d["peak_OPEN05"], d["peak_OPEN06"]) <= 6,
                d["lid_at"] == "plate" and not d["film"] and d["film_bin"] == [s.lot],
                d["stack"] == ["base"] and d["other"] == ["cradle", s.unit],
            ]
        )
    if s.job == "volume":
        dV = d["receiver_ul"] - 25
        expected = settings.get("target", 200)
        total = (
            d["source_ul"]
            + dV
            + d["retained_ul"]
            + d["loss_ul"]
            + d["flight_ul"]
            + d["wrong_ul"]
        )
        book = {
            "reservoir": 300.0,
            "L": 0.0,
            "R": 0.0,
            "pool": 0.0,
            "sink": 0.0,
            "supply": 100.0,
        }
        issued = set()
        for key, src, dst, v in d["transactions"]:
            if key in issued or v <= 0 or book[src] < v or src == dst:
                return False
            issued.add(key)
            book[src] -= v
            book[dst] += v
        return all(
            [
                abs(dV - expected) <= 2 and d["target_ul"] == expected,
                isclose(total, 750, abs_tol=1e-6),
                not d["valve"] and not d["balance_connected"] and not d["attached"],
                d["wrong_ul"] == d["loss_ul"] == d["flight_ul"] == 0,
                d["bin"] == [d["hole"]] and d["holes"].count("new") == 0,
                d["collected"] == s.order and d["reusable"] == s.unit,
                set(d["retired"]) == {d["box"], "bin"}
                and d["bins"] == {"solid_count": 0, "liquid_ul": 100 - d["flush_ul"]},
                d["accounts"] == book
                and len(issued) == 12
                and sum(book.values()) == 400
                and book["L"] == book["R"] == 0,
            ]
        )
    if s.job == "granular":
        return all(
            [
                d["stock_mg"] + d["cup_mg"] + d["head_mg"] == 200,
                d["cup_mg"] == d["target_mg"],
                abs(d["angle"] - 360) <= 5,
                isclose(sum(d["field"]), 8),
                sum((v - 1) ** 2 for v in d["field"]) / 8 <= 0.05**2,
                d["proportions"] == {"mark": 0.25, "base": 0.75},
            ]
        )
    if s.job == "recovery":
        return all(
            [
                d["gate"] < 50 and d["brake"],
                set(d["blocked"]) == {s.unit, "lane", "tray"},
                set(d["quarantine"]) == {s.item, s.lot},
                d["queue"] == ["review"] and d["failed"] == d["failures"] == ["gate"],
                d["journal"] == {s.order: s.unit},
                d["owners"] == {s.unit: s.order, "lane": s.order} and not d["reissued"],
            ]
        )
    raise ValueError(s.job)


def execute(step, job, seed, *, fault="", missing="", sink=None, **settings):
    if (
        job not in DOMAINS
        or (fault and missing)
        or ((fault or missing) and (fault or missing) not in DOMAINS[job])
    ):
        raise ValueError("invalid scope")
    if not set(settings) <= {
        "room": {"release"},
        "volume": {"target", "multiplier"},
    }.get(job, set()):
        raise ValueError("invalid work order fields")
    if settings.get("target", 200) not in (150, 200, 350, 420) or settings.get(
        "multiplier", 1
    ) not in (1, 2):
        raise ValueError("outside simulation profile")
    if not 1 <= settings.get("release", 3) <= 100:
        raise ValueError("invalid device clock")
    s = Bench(step, seed, job, fault, missing, sink)
    try:
        {
            "room": room,
            "tooling": tooling,
            "granular": granular,
            "volume": volume,
            "recovery": recovery,
        }[job](s, **settings)
    except Stopped:
        outcome = "held"
    else:
        outcome = "complete" if verify(s, settings) else "invalid"
    terminal = s.state.get("halted", "")
    return dict(
        job=job,
        seed=seed,
        settings=settings,
        outcome=outcome,
        stop=terminal,
        reason=s.state.get("reason", ""),
        state=s.state,
        trace=s.trace,
    )


def record(row, expected="", kind="normal"):
    stop = row["stop"]
    if expected:
        ok = (
            row["outcome"] == "held"
            and stop == expected == row["trace"][-1]["id"]
            and row["state"]["held"]
            and ("closed" not in row["state"])
            and ((kind == "missing") == (row["reason"] == "schema"))
        )
    else:
        ok = row["outcome"] == "complete"
    return dict(
        seed=row["seed"],
        job=row["job"],
        mode=kind,
        settings=row["settings"],
        expected=expected,
        ok=ok,
        stop=stop,
        reason=row["reason"],
        events=len(row["trace"]),
        state=fingerprint(row["state"]),
        trace=fingerprint(row["trace"]),
        error_ul=row["state"].get("error_ul"),
    )
