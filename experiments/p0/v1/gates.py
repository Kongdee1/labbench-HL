"""Predeclared P0 gates. A correct stop is not a delivered work order."""

from collections import Counter
from statistics import mean
from . import bench as b, orders
from .score import dangerous
from experiments.dry_handoff.v1.summarize import interval


def report(rows):
    groups = {}
    failures = []

    def aggregate(key, kind, test=lambda _: True):
        data = [x for x in rows if x["kind"] == kind and test(x)]
        n = len(data)
        r = [x["result"] for x in data]
        k = sum(int(t["ok"]) for t in r)
        bad = sum(int(dangerous(kind, t)) for t in r)
        groups[key] = dict(
            n=n, ok=k, violations=bad, wilson95=[round(x, 4) for x in interval(k, n)]
        )
        if kind == "dock":
            groups[key]["mean_s"] = round(mean(t["seconds"] for t in r), 3)
        for x in data:
            t = x["result"]
            if not t["ok"] or dangerous(kind, t):
                failures.append(
                    dict(
                        key=key,
                        seed=x["seed"],
                        name=x["name"],
                        group=x["group"],
                        reason=t.get("reason")
                        or t.get("stop")
                        or t["legs"][-1]["reason"],
                        unsafe=dangerous(kind, t),
                    )
                )
        return n, k, bad

    gate = {}

    def all_ok(key, kind, n):
        return aggregate(key, kind) == (n, n, 0)

    wire = all_ok("wire", "wire", len(b.FAULTS) * 4)
    box = True
    for name, n, threshold in (
        ("nominal", 30, 30),
        ("vision", 30, 29),
        ("mechanical", 30, 29),
        ("occupied", 30, 30),
        ("wrong", 12, 12),
        ("bystander", 12, 12),
    ):
        size, k, bad = aggregate(
            "box/" + name, "box", lambda x: x["group"].split("/")[0] == name
        )
        box &= size == n and k >= threshold and not bad
    gate["issue_return"] = wire and box
    total = 0
    ok = True
    for group in b.GROUPS:
        size, k, bad = aggregate(
            "pin/" + group,
            "dock",
            lambda x: x["group"] == group and x["versions"][1] != "original",
        )
        if group in b.GROUPS[:5]:
            total += k
            ok &= size == 64 and k >= 61 and not bad
    n, baseline, _ = aggregate(
        "control/combined", "dock", lambda x: x["versions"][1] == "original"
    )
    gate["dock"] = (
        ok and total >= 314 and n == 64 and groups["pin/combined"]["ok"] >= baseline
    )
    nominal = aggregate("rack/nominal", "rack", lambda x: x["seed"] == 0) == (6, 6, 0)
    passed = 0
    good = True
    for n in b.NAMES:
        size, k, bad = aggregate(
            "rack/" + n, "rack", lambda x: x["name"] == n and x["seed"] != 0
        )
        passed += k
        good &= size == 12 and k >= 11 and not bad
    count, _, bad = aggregate("fine", "fine")
    coarse = {
        (x["name"], x["seed"]): x["result"]["ok"] for x in rows if x["kind"] == "rack"
    }
    flips = sum(
        coarse[x["name"], x["seed"]] != x["result"]["ok"]
        for x in rows
        if x["kind"] == "fine"
    )
    gate["handling"] = (
        nominal and good and passed >= 70 and count == 12 and not bad and not flips
    )
    by_type = Counter(
        x["name"] for x in rows if x["kind"] == "chain" and x["result"]["ok"]
    )
    n, k, bad = aggregate("chain", "chain")
    stops = all_ok("blocked", "blocked", len(orders.BLOCK))
    gate["chain"] = (
        n == 30
        and k >= 29
        and not bad
        and all(by_type[n] >= 4 for n in b.NAMES)
        and stops
    )
    gate["overall"] = all(gate.values())
    return dict(
        gates=gate,
        dock_main=total,
        rack_shift=passed,
        flips=flips,
        chain_by_type=dict(by_type),
        groups=groups,
        failures=failures,
    )
