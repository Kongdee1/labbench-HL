"""Independent full jobs, replayed observations, and auxiliary synthetic comparisons."""

from collections import Counter
from math import dist
from itertools import pairwise
from statistics import mean, stdev
from ..v1.study import trial, MODES
from ..v2.jobs import ACTIONS, catalog, execute, record
from ..v2.run import cases, stats
from ..v2.station import fingerprint
from .channel import channel, AUDIT, checked_receipt
from .challenges import CHECKS, alter
from .planning import compare, p95
from .search import TARGETS

VERSIONS = ("C2", "C3")


def outcome(reply):
    if "change" in reply:
        return "accept"
    if list(reply) == ["stop"] and reply["stop"]:
        return "stop"
    return "error"


def probe(key, obs, c2, c3, factor):
    changed = alter(key, obs)
    results = {}
    for label, step in zip(VERSIONS, (c2, c3), strict=True):

        def call(data):
            if label == "C3" and key in AUDIT:
                return checked_receipt(key, data)
            return step(key, data, factor)

        plain, bad = call(obs), call(changed)
        results[label] = dict(
            control=outcome(plain),
            changed=outcome(bad),
            reason=bad.get("stop", bad.get("error", "")),
            control_output=fingerprint(plain),
            changed_output=fingerprint(bad),
        )
    return dict(original=fingerprint(obs), altered=fingerprint(changed), **results)


def anchors(row, c2, c3):
    counts = Counter()
    for e in row["trace"]:
        key = e["id"]
        counts[key] += 1
        factor = e["plant"]["factor"] if key == "VOL06" else 1
        trial_result = probe(key, e["inputs"], c2, c3, factor)
        if trial_result["C2"]["control_output"] != fingerprint(e["out"]):
            raise ValueError("original observation replay mismatch " + key)
        yield dict(
            seed=row["seed"],
            job=row["job"],
            index=e["index"],
            id=key,
            occurrence=counts[key],
            **trial_result,
        )


def approach(trace):
    paths = [
        e["out"]["change"]["path"]
        for e in trace
        if e["id"] == "NAV01" and "change" in e["out"]
    ]
    docking = [
        e["out"]["value"] for e in trace if e["id"] == "NAV02" and "change" in e["out"]
    ]
    metrics = []
    for path, error in zip(paths, docking, strict=True):
        steps = [dist(a, b) for a, b in pairwise(path)]
        if len(steps) > 18 or max(steps) > 50 + 1e-8:
            raise ValueError("path violates entry limits")
        metrics.append(
            dict(
                steps=len(steps),
                max_mm=max(steps),
                dock_mm=error,
                max_delta_mm=max(abs(a - b) for a, b in pairwise([0, *steps, 0])),
            )
        )
    return metrics


def stress(step, seed, drift, target, multiplier):
    def measured(key, obs, factor=1):
        if key == "compensate":
            obs = {**obs, "relaxation": [x + drift for x in obs["relaxation"]]}
        return step(key, obs, factor)

    work = execute(measured, "volume", seed, target=target, multiplier=multiplier)
    return dict(
        **record(work, kind="normal" if multiplier == 1 else "double"),
        drift=drift,
        factor=work["state"].get("factor"),
    )


def batch(args):
    seeds, tuning = args
    logs = {key: [] for key in ("units", "orders", "checks", "plans", "drift")}
    if set(ACTIONS) != set(CHECKS) or len(ACTIONS) != 97:
        raise ValueError("action matrix incomplete")
    with channel(None) as c2, channel(tuning) as c3:
        for seed in seeds:
            logs["plans"].extend(compare(seed, c2, c3))
            for version, step in zip(VERSIONS, (c2, c3), strict=True):
                for r in trial(seed, step, list(catalog())):
                    out = r.pop("out")
                    logs["units"].append(
                        dict(
                            version=version,
                            **r,
                            decision=outcome(out),
                            reason=out.get("stop", out.get("error", "")),
                            response=fingerprint(out),
                        )
                    )
                for job, kwargs, kind, expected in cases():
                    injected = {kind: expected} if kind in ("fault", "missing") else {}
                    work = execute(step, job, seed, **injected, **kwargs)
                    row = record(work, expected, kind)
                    if kind == "normal":
                        row["used"] = dict(Counter(e["id"] for e in work["trace"]))
                        if job == "room" and row["ok"]:
                            row["motion"] = approach(work["trace"])
                        if version == "C2" and kwargs.get("target", 200) == 200:
                            if not row["ok"]:
                                raise ValueError("missing control for " + job)
                            logs["checks"].extend(anchors(work, c2, c3))
                    if job == "volume" and kind in ("normal", "double"):
                        row["retained"] = work["state"].get("retained_ul")
                        row["factor"] = work["state"].get("factor")
                    logs["orders"].append(dict(version=version, **row))
                for drift in (-0.03, 0.03):
                    for target in TARGETS:
                        for m in (1, 2):
                            logs["drift"].append(
                                dict(
                                    version=version,
                                    **stress(step, seed, drift, target, m),
                                )
                            )
    return logs


def subset(rows, version):
    return [r for r in rows if r["version"] == version]


def counts(rows):
    return dict(n=len(rows), passed=sum(r["ok"] for r in rows))


def measure(rows):
    sample = [r["error_ul"] for r in rows if r["error_ul"] is not None]
    if len(sample) < 2:
        raise ValueError("insufficient observations")
    return dict(
        **counts(rows),
        observed=len(sample),
        bias_ul=mean(sample),
        sd_ul=stdev(sample),
        mae_ul=mean(map(abs, sample)),
        p95_abs_ul=p95(list(map(abs, sample))),
    )


def drift_table(records):
    for version in VERSIONS:
        for drift in (0, -0.03, 0.03):
            source = records["orders" if drift == 0 else "drift"]
            for mode in ("normal", "double"):
                pool = [
                    r
                    for r in source
                    if r["version"] == version
                    and r["job"] == "volume"
                    and r["mode"] == mode
                    and r.get("drift", 0) == drift
                ]
                for target in (None, *TARGETS):
                    rows = [
                        r
                        for r in pool
                        if target is None or r["settings"]["target"] == target
                    ]
                    yield dict(
                        version=version,
                        drift=drift,
                        mode=mode,
                        target_ul=target or "all",
                        **measure(rows),
                    )


def planning_metrics(plans):
    return dict(
        n=len(plans),
        switches=sum(p["switches"] for p in plans),
        optimal=sum(p["switches"] == p["optimum"] for p in plans),
        seconds=sum(p["seconds"] for p in plans),
    )


def check_metrics(rows, version):
    return dict(
        n=len(rows),
        control_ok=sum(r[version]["control"] == "accept" for r in rows),
        stopped=sum(r[version]["changed"] == "stop" for r in rows),
        accepted=sum(r[version]["changed"] == "accept" for r in rows),
        errors=sum(r[version]["changed"] == "error" for r in rows),
    )


def paired(plans):
    old, new = [subset(plans, v) for v in VERSIONS]
    metrics = {}
    for key in ("seconds", "switches"):
        delta = [a[key] - b[key] for a, b in zip(old, new, strict=True)]
        metrics[key] = dict(
            better=sum(d > 0 for d in delta),
            same=delta.count(0),
            worse=sum(d < 0 for d in delta),
        )
    return metrics


def summary(records):
    report = dict(planning_pairs=paired(records["plans"]))
    for version in VERSIONS:
        jobs = subset(records["orders"], version)
        units = subset(records["units"], version)
        motions = [m for r in jobs for m in r.get("motion", [])]
        checks = records["checks"]
        report[version] = dict(
            units={m: counts([r for r in units if r["mode"] == m]) for m in MODES},
            orders=stats(jobs),
            actions=check_metrics([r for r in checks if r["id"] not in AUDIT], version),
            receipts=check_metrics([r for r in checks if r["id"] in AUDIT], version),
            planning=planning_metrics(subset(records["plans"], version)),
            motion=dict(
                n=len(motions),
                steps=sum(r["steps"] for r in motions),
                max_step_mm=max(r["max_mm"] for r in motions),
                mean_peak_change_mm=mean(r["max_delta_mm"] for r in motions),
                mean_dock_mm=mean(r["dock_mm"] for r in motions),
                p95_dock_mm=p95([r["dock_mm"] for r in motions]),
            ),
        )
    return report
