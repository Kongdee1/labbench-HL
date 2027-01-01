"""Public search over frozen C3 compensation parameters. Digital units only."""

from itertools import product
from math import ceil
from statistics import mean

from ...capabilities.v2 import jobs, quantity
from ...capabilities.v2.station import Bench, Stopped
from ...capabilities.v3.channel import channel
from ...capabilities.v3.run import frozen, csv_bytes, document

TARGETS = (150, 200, 350, 420)


def sample(step, seed, target, multiplier, tool=None, item=None):
    s = Bench(step, seed, "volume")
    if tool:
        s.unit = tool
        s.item = item
    try:
        quantity.volume(s, target=target, multiplier=multiplier)
        ok = jobs.verify(s, {"target": target})
    except Stopped:
        ok = False
    d = s.state
    return dict(
        seed=seed,
        target=target,
        multiplier=multiplier,
        ok=ok,
        error_ul=d.get("error_ul"),
        stop=d.get("halted", ""),
        curve=d["curve"]["version"],
        tool=s.unit,
        well=s.item,
        scale_off=not d["balance_connected"],
        factor=d.get("factor"),
    )


def batch(params, start, count):
    with channel(params) as step:
        return [
            sample(step, seed, v, m)
            for seed, v, m in product(range(start, start + count), TARGETS, (1, 2))
        ]


def stats(rows):
    series = sorted(abs(r["error_ul"]) for r in rows if r["error_ul"] is not None)
    return dict(
        total=len(rows),
        failed=sum(not r["ok"] for r in rows),
        p95=series[ceil(0.95 * len(series)) - 1],
        mae=mean(series),
        maximum=series[-1],
    )


def search():
    settings = [frozen()] + [
        list(p)
        for p in product((0.05, 0.12, 0.25), (0.86, 0.92, 0.98), (0.025, 0.04, 0.055))
    ]
    scores = []
    records = []
    for i, p in enumerate(settings):
        trials = batch(p, 67000, 8)
        scores.append(dict(id=i, params=p, **stats(trials)))
        records.extend(dict(candidate=i, **r) for r in trials)
    best = min(scores, key=lambda s: (s["failed"], s["p95"], s["mae"]))
    return best["params"], {
        "search.csv": csv_bytes(records),
        "candidates.json": document(scores),
    }


def compare(params, start):
    base = batch(frozen(), start, 32)
    current = batch(params, start, 32)
    if any(
        (a["curve"], a["target"], a["seed"], a["multiplier"])
        != (b["curve"], b["target"], b["seed"], b["multiplier"])
        for a, b in zip(base, current, strict=True)
    ):
        raise ValueError("different calibration")
    pairs = [
        dict(
            **b,
            c3_error_ul=a["error_ul"],
            c3_ok=a["ok"],
            worse=abs(b["error_ul"]) > abs(a["error_ul"]),
        )
        for a, b in zip(base, current)
    ]
    return dict(
        c3=stats(base), selected=stats(current), worse=sum(r["worse"] for r in pairs)
    ), csv_bytes(pairs)
