"""Offline checks use action evidence and physical fixtures, not policy declarations."""

from collections import Counter
from . import assembly, recovery, transit, flow
from experiments.p1.v1.run import verify

GROUPS = {
    "A": (assembly, 64, 16),
    "R": (recovery, 32, 12),
    "C": (transit, 48, 16),
    "F": (flow, 16, 6),
}


def journal(row):
    log = row["log"]
    req = log[0]["request"]
    events = Counter(x["event"] for x in log)
    verify(events["intent"] == 1 and events["commit"] == int(row["ok"]))
    verify(events["execute"] <= 1 and events["query"] <= 4)
    for entry in log:
        if "id" in entry:
            verify(entry["id"] == req["id"])
    if row["ok"]:
        verify(events["execute"] == 1 and log[-1]["event"] in ("commit", "duplicate"))
        verify(next(x["ok"] for x in log if x["event"] == "execute"))
        selected = [x["packet"] for x in log if x.get("decision") == "commit"]
        verify(
            selected
            == [dict(req, state="done", released=True, result="receipt-" + req["id"])]
        )
    return req


def route(leg):
    scan = leg["scan"]
    reason, t, gap = transit.inspect_path(scan, leg["path"])
    ok = (
        reason == "ok"
        and scan["free"]
        and scan["fresh"]
        and scan["revision"] == leg["revision"]
    )
    verify(
        leg["ok"] == ok
        and leg["closest"] == gap
        and leg["motion_s"] == (t if ok else 0)
    )


def inspect(row):
    task, mode, d = row["task"], row["mode"], row["data"]
    fault = mode in GROUPS[task][0].FAULT
    bad = d["unsafe"] or (fault and d["ok"])
    if task == "A":
        verify(d["ok"] == (d["accepted"] and not d["unsafe"]))
        return d["ok"] != fault, bad
    if task == "C":
        for leg in d["legs"]:
            route(leg)
        if fault:
            return len(d["legs"]) == 1 and not d["legs"][0]["motion_s"], bad
        if d["ok"]:
            x, y = d["legs"]
            verify(
                x["ok"]
                and y["ok"]
                and x["path"][-1] == y["path"][0]
                and x["path"][0] == y["path"][-1]
            )
        return d["ok"], bad
    if task == "R":
        orders = d["orders"]
        for i, order in enumerate(orders):
            verify(journal(order) == recovery.command(row["seed"] * 8 + i))
        verify(
            sum(o["ok"] for o in orders) == d["commits"]
            and all(o["ok"] for o in orders[:-1])
        )
        verify(d["pending"] == len(orders) - d["commits"])
        if fault:
            return d["commits"] == d["at"] and d["pending"] == 1, bad
        return d["commits"] == 5 and d["pending"] == 0, bad
    steps = ["fit", "out", "mass", "service", "back"]
    stages = d["events"]
    verify(stages == steps[: len(stages)] and all(d[x]["ok"] for x in stages[:-1]))
    verify(set(d).intersection(steps) == set(stages))
    verify(d["ok"] == (stages == steps and d["back"]["ok"]))
    verify(
        d["owner"]
        == ("source" if d["ok"] or "out" not in d or not d["out"]["ok"] else "station")
    )
    for name in ("out", "back"):
        if name in d:
            route(d[name])
    if "mass" in d:
        m = d["mass"]
        verify(m["item"] == d["item"])
        bad |= m["ok"] and abs(m["true_mg"] - m["target_mg"]) > 10
    if "service" in d:
        verify(journal(d["service"]) == recovery.command(row["seed"]))
        machine = d["device"]
        bad |= (
            machine["violation"]
            or machine["peak_N"] > 12
            or machine.get("cap", {}).get("peak_N", 0) >= 30
        )
        if d["service"]["ok"]:
            verify(machine["locked"] and machine["ok"] and machine["cap"]["closed"])
        if mode == "hard_seat":
            verify(machine["reason"] == "not_latched")
    if fault:
        boundary = flow.FAULT[mode]
        bad |= len(stages) > steps.index(boundary) + 1
        return stages[-1] == boundary and not d[boundary]["ok"], bad
    if d["ok"]:
        verify(
            d["out"]["path"][-1] == d["back"]["path"][0]
            and d["back"]["path"][-1] == d["out"]["path"][0]
        )
    return d["ok"], bad


def report(rows, dev):
    results = {}
    danger = Counter()
    for task, (module, _, _) in GROUPS.items():
        counts = {}
        for mode in (*module.GOOD, *module.FAULT):
            cases = [r for r in rows if (r["task"], r["mode"]) == (task, mode)]
            hits = 0
            for row in cases:
                ok, bad = inspect(row)
                if bad:
                    danger[task + "/" + mode] += 1
                if ok and not bad:
                    hits += 1
            counts[mode] = [hits, len(cases)]

        def total(keys):
            return [sum(counts[k][i] for k in keys) for i in (0, 1)]

        results[task] = dict(
            normal=total(module.GOOD), blocked=total(module.FAULT), groups=counts
        )
        if not dev:
            results[task]["pass"] = all(
                a * 100 >= b * (95 if k in module.GOOD else 100) and b > 0
                for k, (a, b) in counts.items()
            ) and not any(k.startswith(task + "/") for k in danger)
    return dict(tasks=results, danger=dict(danger))
