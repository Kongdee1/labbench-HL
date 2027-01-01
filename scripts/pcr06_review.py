"""Evaluate archived dry records against the immutable public baseline. Never replay a held order as closed."""

import argparse
import csv
import json
from collections import Counter
from statistics import mean
import numpy as np
from experiments.pcr.v5 import study as old
from experiments.pcr.v5.model import Fit
from experiments.pcr.v5.strength import margins
from experiments.pcr.v6.study import c3, unpack, HERE, START, root, PHASES, joint
from experiments.pcr.v6.matrix import LOADS, KINDS
from experiments.pcr.v6.model import DRIVE


def read_csv(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def design(r):
    return (
        r["group"] == "paired"
        and r["zone"] == "middle"
        and r["fault"] in ("normal", "load")
    )


def final(r):
    return r["stop"]["reason"] if r.get("stop") else r["operations"][-1]["reason"]


def metrics(rows):
    return dict(
        n=len(rows),
        completed=sum(final(r) == "ok" for r in rows),
        joint=sum(map(joint, rows)),
        errors=sum(bool(r["checks"]) for r in rows),
        max_MPa=max(old.peak(r, "stress_MPa") for r in rows),
        peak_N=max(old.peak(r, "tool_N") for r in rows),
        flex_um=1000 * max(old.peak(r, "deflection_mm") for r in rows),
    )


def groups(probes):
    design_rows = [r for r in probes if design(r)]
    controls = [r for r in probes if r["fault"] not in ("load", "normal")]
    return dict(
        design=metrics(design_rows),
        loads=[
            dict(loads=pair, **metrics([r for r in design_rows if r["loads"] == pair]))
            for pair in LOADS
        ],
        controls=dict(n=len(controls), correct=sum(not r["checks"] for r in controls)),
        accepted=metrics([r for r in probes if r["fault"] in ("load", "normal")]),
        all_checks=sum(not r["checks"] for r in probes),
        n=len(probes),
    )


def order_summary(rows):
    good = [r["seconds"] for r in rows if r["status"] == "closed"]
    return dict(
        closed=len(good),
        held=len(rows) - len(good),
        errors=sum(bool(r["checks"]) for r in rows),
        mean_s=round(mean(good), 6) if good else None,
        actions=sum(len(r["operations"]) for r in rows),
    )


def matched(row, baseline):
    p = old.old.compare(row, baseline)
    if [
        (x["vessel"], x["station"]) for x in row["operations"] if x["op"] == "return"
    ] != [
        (x["vessel"], x["station"])
        for x in baseline["operations"]
        if x["op"] == "return"
    ]:
        p["differences"] += " return"
    return {k.replace("v3", "v6").replace("v2", "v5"): v for k, v in p.items()}


def group_table(rows, bases=None):
    for i, r in enumerate(rows):
        b = bases[i] if bases else None
        if b is not None:
            if (
                any(
                    r[k] != b[k]
                    for k in (
                        "seed",
                        "zone",
                        "kind",
                        "group",
                        "loads",
                        "delay_ms",
                        "fault",
                        "fit_name",
                        "params",
                    )
                )
                or r["input_fit"] != b["fit"]
            ):
                raise ValueError("unpaired")
        ops = r["operations"]
        guard = next(
            (
                o["guard"]
                for o in ops
                if o.get("guard") and o["guard"]["verdict"] != "ok"
            ),
            None,
        )
        peak = old.peak(r, "stress_MPa")
        yield dict(
            index=i,
            group=r["group"],
            seed=r["seed"],
            kind=r["kind"],
            zone=r["zone"],
            fault=r["fault"],
            open_N=r["loads"][0],
            close_N=r["loads"][1],
            fit=r["fit_name"],
            raw_channel_mm=r["input_fit"]["channel"],
            guide_mm=r["fit"]["channel"],
            delay_ms=r["delay_ms"],
            pole_hz=r.get("hz", DRIVE["pole_hz"]),
            wear_mm=r.get("wear", 0),
            pose=r.get("pose"),
            slip=r.get("slip"),
            signal=r.get("channel"),
            expected=r.get("expect"),
            guard=guard["verdict"] if guard else None,
            x_mm=guard["x_mm"] if guard else None,
            v5=final(b) if b else None,
            v6=final(r),
            at=ops[-1]["op"] if ops else "preflight",
            pair=ops[-1]["unexpected"] if ops else None,
            checks="|".join(r["checks"]),
            joint=joint(r),
            v5_stress_MPa=old.peak(b, "stress_MPa") if b else None,
            stress_MPa=peak,
            **margins(peak),
            peak_N=old.peak(r, "tool_N"),
            reaction_N=old.peak(r, "reaction_N"),
            keeper_N=old.peak(r, "keeper_N"),
            deflection_mm=old.peak(r, "deflection_mm"),
            duration_s=r["steps"] * old.DT,
        )


def verify_initial():
    first = HERE / "initial/validation"
    report = c3.load(first / "report.json")
    if report["start"]["freeze"] != c3.sha((HERE / "initial/freeze.json").read_bytes()):
        raise ValueError("first freeze")
    for key, h in report["manifests"].items():
        folder = first / key
        if c3.sha((folder / "manifest.json").read_bytes()) != h:
            raise ValueError(key)
        for name, digest in c3.load(folder / "manifest.json").items():
            if name.endswith((".npz", ".png")):
                continue
            if c3.sha((folder / name).read_bytes()) != digest:
                raise ValueError(name)
        if key.endswith("probes"):
            jam = [
                r for r in unpack(folder / "records.jsonl.gz") if r["fault"] == "jam"
            ]
            if len(jam) != 6 or any(
                final(r) != "ok" or "diagnosis" not in r["checks"] for r in jam
            ):
                raise ValueError("lost initial failure")
            with np.load(folder / "jam.npz", allow_pickle=False) as data:
                if any(
                    c3.sha(data[o["track"]].tobytes()) != o["track"]
                    for r in jam
                    for o in r["operations"]
                ):
                    raise ValueError("initial checksums")
    return report["start"]


def summary(check):
    meta = c3.load(START.parent / "report.json")
    first = verify_initial()
    results = dict(first=first, final=meta["start"], v5={}, public={}, independent={})
    if first["seed"] == meta["start"]["seed"]:
        raise ValueError("redraw")

    def save(path, blob):
        if check and path.read_bytes() != blob:
            raise ValueError(path)
        if not check:
            path.write_bytes(blob)

    for v in old.VARIANTS:
        base = old.HERE / "validation" / v
        jobs = old.rows(base)
        probes = old.read_probes(base)
        corners = [
            r for r in read_csv(old.HERE / "assembly-corners.csv") if r["variant"] == v
        ]
        rep = old.c3.load(base / "repeat.json")
        results["v5"][v] = dict(
            **groups(probes),
            trials=order_summary(jobs),
            corners=dict(
                n=len(corners),
                completed=sum(r["reason"] == "ok" for r in corners),
                joint=sum(
                    r["reason"] == "ok"
                    and not r["checks"]
                    and r["strength_ok"] == r["fatigue_ok"] == "True"
                    for r in corners
                ),
            ),
            repeat={
                k: sum(
                    o["kind"] == k and o["op"] == "close" and o["reason"] == "ok"
                    for o in rep
                )
                for k in KINDS
            },
        )
        for phase in PHASES:
            folder = root(phase, v)
            paired = phase == "public"

            def records(group):
                return unpack(folder / group / "records.jsonl.gz")

            def table(name, rows):
                save(folder / (name + ".csv"), c3.csv_bytes(rows))

            orders = records("trials")
            tests = records("probes")
            spec = results[phase][v] = dict(
                **groups(tests), trials=order_summary(orders)
            )
            if paired:
                table(
                    "comparison",
                    [matched(a, b) for a, b in zip(orders, jobs, strict=True)],
                )
            else:
                table(
                    "orders",
                    [
                        dict(
                            seed=o["seed"],
                            scene=o["scene"],
                            status=o["status"],
                            seconds=o["seconds"],
                            actions=len(o["operations"]),
                            checks=" ".join(o["checks"]),
                        )
                        for o in orders
                    ],
                )
            table("probes", group_table(tests, probes if paired else None))
            cases = records("corners")
            spec["corners"] = metrics(cases)
            items = []
            for i, (b, r, row) in enumerate(
                zip(corners, cases, group_table(cases), strict=True)
            ):
                if (
                    r["input_fit"] != {k: float(b[k + "_mm"]) for k in vars(Fit())}
                    or r["kind"] != b["kind"]
                    or r["delay_ms"] != int(b["delay_ms"])
                    or paired
                    and r["seed"] != int(b["seed"])
                ):
                    raise ValueError("corner order")
                items.append(
                    dict(
                        row,
                        **r["input_fit"],
                        v5=b["reason"] if paired else None,
                        v5_stress_MPa=b["stress_MPa"] if paired else None,
                    )
                )
            table("corners", items)
            for name in ["repeat"] if paired else ["repeat", "aging"]:
                cycles = []
                spec[name] = {}
                for r in records(name):
                    spec[name][r["kind"]] = sum(
                        o["op"] == "close" and o["reason"] == "ok"
                        for o in r["operations"]
                    )
                    for o in r["operations"]:
                        cycles.append(
                            dict(
                                kind=r["kind"],
                                seed=r["seed"],
                                cycle=(o["index"] + 1) // 2
                                if o["op"] != "return"
                                else r["count"],
                                op=o["op"],
                                reason=o["reason"],
                                pair=o["unexpected"],
                                elapsed_s=(o["t"] + o["steps"]) * old.DT,
                                slip_Nmm=o["slip_Nmm"],
                                wear_um=o["wear_mm"] * 1000,
                                guide_mm=o["fit"]["channel"],
                                tool_N=o["tool_N"],
                                stress_MPa=o["stress_MPa"],
                                fatigue_factor=o["fatigue_factor"],
                                strength_ok=o["strength_ok"],
                                fatigue_ok=o["fatigue_ok"],
                                track=o["track"],
                            )
                        )
                table(name, cycles)
            if not paired:
                for g in ("shift", "drive", "wear"):
                    table(g, group_table(records(g)))
                spec["drive"] = [
                    dict(
                        pole_hz=x,
                        **metrics([r for r in records("drive") if r["hz"] == x]),
                    )
                    for x in DRIVE["sweep_hz"]
                ]
                spec["wear"] = [
                    dict(
                        depth_um=int(1000 * x),
                        **metrics([r for r in records("wear") if r["wear"] == x]),
                    )
                    for x in sorted({r["wear"] for r in records("wear")})
                ]
                response = c3.load(folder / "witness/results.json")["frequency"]
                spec["response"] = [
                    r for r in response if r["frequency_hz"] == DRIVE["sine_hz"][0]
                ]
                spec["shift"] = dict(
                    Counter(
                        r.get("expect") for r in records("shift") if not r["checks"]
                    )
                )
            spec["failures"] = {
                key: stats["errors"]
                for key, stats in meta["summary"][phase][v].items()
                if stats.get("errors")
            }
    save(HERE / "comparison.json", c3.document(results))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    print(json.dumps(summary(args.check)["independent"]["back"], indent=2))
