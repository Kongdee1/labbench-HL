"""Recompute acceptance from instrument records, physical verdicts and stage order."""

from collections import Counter
from experiments.p0.v1.score import dangerous
from . import device, flow, mass
from .run import b, GROUPS, VAL, cases_for, verify, read


def inspect(row):
    task, mode = row["task"], row["mode"]
    fault = mode in GROUPS[task][1]
    bad = False
    if "mass" in row:
        a = row["mass"]
        verify(a["ok"] == (a["net_mg"] is not None))
        if a["ok"]:
            bad |= (
                abs(a["true_mg"] - mass.TARGET) > 10
                or len(a["net_mg"]) != 2
                or any(abs(x - mass.TARGET) > 10 for x in a["net_mg"])
                or mode in mass.FAULT
            )
    if "device" in row:
        d = row["device"]
        cap = d.get("cap", {})
        bad |= (
            d["violation"]
            or d["peak_N"] > 12
            or cap.get("peak_N", 0) >= 30
            or cap.get("stop") in ("load_stop", "interference")
        )
        stages = [x["stage"] for x in d["log"]]
        verify(stages == ["open", "extend", "retract", "close"][: len(stages)])
        if d["ok"]:
            verify(
                d["locked"]
                and not any(d["pos_mm"].values())
                and len(stages) == 4
                and cap["stop"] == "ok"
                and cap["closed"]
                and cap["min_away_deg"] >= 90
                and cap["final_deg"] < 1
            )
        if mode in device.FAULT:
            bad |= d["ok"]
            if d["stage"] != device.BLOCK[mode]:
                return False, bad
            if (
                mode in ("tight", "hard_seat", "rebound")
                and d["reason"]
                != {
                    "tight": "prestop",
                    "hard_seat": "not_latched",
                    "rebound": "rebounded",
                }[mode]
            ):
                return False, bad
    if task in ("M", "D"):
        ok = row["mass" if task == "M" else "device"]["ok"]
        return ok != fault, bad
    steps = (
        ["issue", "mass", "pin", "device", "scan", "back"]
        if task == "F"
        else ["issue", "scan", "back"]
    )
    events = row["events"]
    verify(
        events == steps[: len(events)] and set(events) == set(steps).intersection(row)
    )
    for stage in events[:-1]:
        verify(row[stage]["ok"])
    for stage in ("issue", "back"):
        if stage in row:
            leg = row[stage]
            bad |= (
                dangerous("box", dict(legs=[leg]))
                or leg["collision"]
                or leg["wrong"]
                or leg["dropped"]
            )
            if leg["ok"]:
                verify(leg["status"] == leg["expected"] and leg["reason"] == "ok")
    if "pin" in row:
        bad |= dangerous("dock", row["pin"])
    verify(row["closed"] == ("back" in row and row["back"]["ok"]))
    if row["closed"]:
        verify(
            row["owner"] == "source"
            and row["back"]["direction"] == row["issue"]["direction"][::-1]
        )
    if not fault:
        return row["closed"], bad
    expected = (
        flow.ORDERS[mode]
        if task == "F"
        else ("issue" if mode in ("occupied", "wrong") else "scan")
    )
    bad |= len(events) > steps.index(expected) + 1 or row["closed"]
    if events[-1] != expected:
        return False, bad
    if expected == "issue":
        return row["issue"]["ok"] and row["issue"]["moves"] == 0 and row["issue"][
            "status"
        ] == mode, bad
    return not row[expected]["ok"] and row["owner"] == "station", bad


def audit(folder, save=False):
    cases = cases_for(folder)
    rows = b.read(folder / "rows.jsonl.gz")
    verify(len(cases) == len(rows))
    passed = Counter()
    danger = Counter()
    counts = Counter()
    for case, row in zip(cases, rows):
        verify(case == tuple(row[k] for k in ("task", "mode", "seed", "version")))
        name = "/".join(case[:2])
        ok, bad = inspect(row)
        counts[name] += 1
        passed[name] += int(ok and not bad)
        if bad:
            danger[name] += 1
    report = dict(
        rows=b.digest(folder / "rows.jsonl.gz"),
        sample=b.digest(folder / "sample.json"),
        danger=dict(danger),
        faults_ok=True,
        summary={},
        by_mode={name: [passed[name], n] for name, n in counts.items()},
    )
    for task, (good, fault, n, k, gate) in GROUPS.items():

        def total(modes):
            return [
                sum(c[task + "/" + mode] for mode in modes) for c in (passed, counts)
            ]

        a, z = total(good), total(fault)
        report["faults_ok"] &= z[0] == z[1]
        summary = dict(completed=a, blocked=z)
        if folder == VAL:
            summary["pass"] = (
                all(passed[task + "/" + m] >= gate for m in good)
                and z[0] == z[1]
                and (task != "L" or a[0] >= 57)
                and not any(g.startswith(task + "/") for g in danger)
            )
        report["summary"][task] = summary
    if save:
        b.write(folder / "results.json", report)
    else:
        verify(read(folder / "results.json") == report)
    return report
