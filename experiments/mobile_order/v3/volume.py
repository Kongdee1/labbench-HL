"""Use the frozen C3 channel, changing only the approved signal compensation."""

from contextlib import contextmanager
from itertools import product
from pathlib import Path
import json
import subprocess
import sys

from ...capabilities.v3 import run as c3
from ...capabilities.v3.channel import channel
from ..v2 import volume as old

TRAIN = 79000
TARGETS = old.TARGETS
OLD = Path(__file__).resolve().parents[1] / "v2"


@contextmanager
def feedback(tuning):
    with (
        channel(c3.frozen()) as check,
        subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-B",
                "-u",
                str(Path(__file__).with_name("compensate.py")),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as proc,
    ):
        slope = None

        def step(key, observed, factor=1):
            nonlocal slope
            if key in ("VOL01", "VOL02", "CAL01"):
                slope = None
            reply = check(key, observed, factor)
            if "change" in reply:
                if key == "VOL02":
                    slope = reply["change"]["curve"]["slope"]
                if key == "compensate":
                    if slope is None:
                        raise ValueError("missing approved curve")
                    signals = [
                        slope,
                        observed["response"],
                        observed["relaxation"],
                        tuning,
                    ]
                    slope = None
                    proc.stdin.write(c3.wire(signals) + b"\n")
                    proc.stdin.flush()
                    value = json.loads(proc.stdout.readline())
                    if not 0.8 <= value <= 2.2:
                        raise ValueError("factor")
                    reply = {"value": value, "change": {"factor": value}}
            return reply

        try:
            yield step
        finally:
            proc.stdin.close()


def batch(params, start, count):
    with feedback(params) as step:
        return [
            old.sample(step, seed, target, level)
            for seed, target, level in product(
                range(start, start + count), TARGETS, (1, 2)
            )
        ]


def groups(rows):
    yield "all", old.stats(rows)
    for t in TARGETS:
        subset = [r for r in rows if r["target"] == t]
        yield str(t), old.stats(subset)
        for level in (1, 2):
            yield (
                f"{t}/{level}",
                old.stats([r for r in subset if r["multiplier"] == level]),
            )


def align(base, rows):
    for a, b in zip(base, rows, strict=True):
        if (
            not a["scale_off"]
            or not b["scale_off"]
            or any(
                a[k] != b[k]
                for k in ("seed", "multiplier", "target", "curve", "tool", "well")
            )
        ):
            raise ValueError("unpaired curve or balance access")


def search():
    base = old.batch(c3.frozen(), TRAIN, 64)
    refs = dict(groups(base))
    scores = []
    trials = [dict(candidate="C3", **r) for r in base]
    for i, tuning in enumerate(
        product((0.04, 0.08), (4.44, 4.50, 4.56), (0.17, 0.2, 0.23))
    ):
        current = batch(tuning, TRAIN, 64)
        align(base, current)
        stats = dict(groups(current))
        loss = sum(
            stats[k][field] / refs[k][field]
            for k in refs
            if "/" in k
            for field in ("mae", "p95")
        )
        scores.append(dict(id=i, tuning=list(tuning), loss=loss, groups=stats))
        trials.extend(dict(candidate=i, **r) for r in current)
    pick = min(
        scores,
        key=lambda s: (
            s["groups"]["all"]["failed"],
            s["loss"],
            s["groups"]["all"]["mae"],
        ),
    )
    return pick["tuning"], {
        "search.csv.gz": gzip_bytes(c3.csv_bytes(trials)),
        "candidates.json": c3.document(
            dict(c3=refs, candidates=scores, selected=pick["id"])
        ),
    }


def gzip_bytes(data):
    import gzip

    return gzip.compress(data, mtime=0)


def compare(tuning, start):
    base = old.batch(c3.frozen(), start, 128)
    prior = old.batch(c3.load(OLD / "freeze.json")["development"]["params"], start, 128)
    current = batch(tuning, start, 128)
    align(base, prior)
    align(base, current)
    pairs = [
        dict(
            **c,
            c3_ul=a["error_ul"],
            mo2_ul=b["error_ul"],
            c3_ok=a["ok"],
            mo2_ok=b["ok"],
            worse_c3=abs(c["error_ul"]) > abs(a["error_ul"]),
            worse_mo2=abs(c["error_ul"]) > abs(b["error_ul"]),
        )
        for a, b, c in zip(base, prior, current, strict=True)
    ]
    results = {
        k: dict(groups(rows))
        for k, rows in (("C3", base), ("MO2", prior), ("MO3", current))
    }
    regressions = [
        f"{k} {field}"
        for k, stats in results["C3"].items()
        if "/" not in k
        for field in ("failed", "mae", "p95")
        if results["MO3"][k][field] > stats[field]
    ]
    summary = dict(
        results=results,
        regressions=regressions,
        worse_c3=sum(p["worse_c3"] for p in pairs),
        worse_mo2=sum(p["worse_mo2"] for p in pairs),
    )
    return summary, {
        "volumes.csv": c3.csv_bytes(pairs),
        "errors.csv": c3.csv_bytes(
            dict(controller=k, group=name, **stats)
            for k, d in results.items()
            for name, stats in d.items()
        ),
    }
