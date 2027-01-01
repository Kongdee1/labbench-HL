"""Conservative switching using public signal quality and commanded travel only."""

from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from itertools import product
from pathlib import Path
import platform
import secrets
import sys

from ..v3 import study as mo
from ..v3.volume import TARGETS, align, channel, feedback, groups, old, c3

HERE = Path(__file__).resolve().parent
LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"
TRAIN = 82000
LIMITS = [0.0] + [v / 100 for v in range(20, 60, 5)]


def eligible(distance, spread, limit):
    return 0 < distance <= limit and 0 <= spread <= 0.05


@contextmanager
def controller(limit):
    details = {}
    with (
        channel(c3.frozen()) as c,
        feedback(c3.load(mo.LOCK)["development"]["tuning"]) as m,
    ):

        def step(key, obs, factor=1):
            if key == "VOL01":
                details.clear()
            result = m(key, obs, factor)
            if key != "compensate" or "change" not in result:
                return result
            base = c(key, obs, factor)
            if "change" not in base:
                return base
            travel = max(base["value"], result["value"]) * abs(obs["response"] - 0.2)
            spread = max(obs["relaxation"]) - min(obs["relaxation"])
            switch = eligible(travel, spread, limit)
            details.update(distance=travel, spread=spread, switched=switch)
            return result if switch else base

        yield step, details


def batch(start, n, limit):
    with controller(limit) as (step, details):
        return [
            dict(**old.sample(step, seed, v, m), **details)
            for seed, v, m in product(range(start, start + n), TARGETS, (1, 2))
        ]


def reference(start, n):
    return old.batch(c3.frozen(), start, n)


def full(start, n):
    # Record the same visible features before committing the full MO3 action.
    with (
        feedback(c3.load(mo.LOCK)["development"]["tuning"]) as step,
        channel(c3.frozen()) as c,
    ):
        signals = {}

        def trace(key, obs, factor=1):
            ans = step(key, obs, factor)
            if key == "compensate":
                alt = c(key, obs, factor)
                signals.update(
                    distance=max(alt["value"], ans["value"])
                    * abs(obs["response"] - 0.2),
                    spread=max(obs["relaxation"]) - min(obs["relaxation"]),
                )
            return ans

        return [
            dict(**old.sample(trace, seed, v, m), **signals)
            for seed, v, m in product(range(start, start + n), TARGETS, (1, 2))
        ]


def regressions(base, model):
    return [
        f"{k} {key}"
        for k in base
        if "/" not in k
        for key in ("failed", "mae", "p95")
        if model[k][key] > base[k][key]
    ]


def study(phase, start, source, limit=None, audit=False):
    files = {}

    def save(name, blob):
        files[name] = c3.artifact(HERE / phase / name, blob, audit)

    dev = phase == "development"
    n = 256 if dev else 512
    with ProcessPoolExecutor(max_workers=3) as pool:
        a = pool.submit(reference, start, n)
        b = pool.submit(full, start, n)
        if not dev:
            live = pool.submit(batch, start, n, limit)
        base = a.result()
        candidate = b.result()
        align(base, candidate)
        controls = dict(groups(base))
        if dev:
            tests = []
            for gate in LIMITS:
                chosen = [
                    b if eligible(b["distance"], b["spread"], gate) else a
                    for a, b in zip(base, candidate, strict=True)
                ]
                metrics = dict(groups(chosen))
                tests.append(
                    dict(
                        limit=gate,
                        switches=sum(x is y for x, y in zip(chosen, candidate)),
                        regressions=regressions(controls, metrics),
                        results=metrics,
                    )
                )
            winner = min(
                (r for r in tests if not r["regressions"]),
                key=lambda r: (r["results"]["all"]["mae"], r["limit"]),
            )
            limit = winner["limit"]
            save("candidates.json", c3.document(tests))
            data = [
                dict(
                    **(b if eligible(b["distance"], b["spread"], limit) else a),
                    switched=eligible(b["distance"], b["spread"], limit),
                )
                for a, b in zip(base, candidate, strict=True)
            ]
        else:
            data = live.result()
        align(base, data)
    pairs = []
    for a, b, r in zip(base, candidate, data, strict=True):
        expected = eligible(b["distance"], b["spread"], limit)
        src = b if expected else a
        if r["switched"] != expected or any(
            src[k] != r[k] for k in ("error_ul", "ok", "factor", "stop")
        ):
            raise ValueError("branch mismatch")
        pairs.append(
            dict(
                seed=r["seed"],
                target=r["target"],
                multiplier=r["multiplier"],
                curve=r["curve"],
                distance=b["distance"],
                spread=b["spread"],
                switched=expected,
                scale_off=r["scale_off"],
                ok=r["ok"],
                c3_ul=a["error_ul"],
                mo3_ul=b["error_ul"],
                error_ul=r["error_ul"],
                worse=abs(r["error_ul"]) > abs(a["error_ul"]),
                better=abs(r["error_ul"]) < abs(a["error_ul"]),
            )
        )
    save("volumes.csv", c3.csv_bytes(pairs))
    metrics = {
        "C3": controls,
        "MO3": dict(groups(candidate)),
        "MO3.1": dict(groups(data)),
    }
    save(
        "errors.csv",
        c3.csv_bytes(
            dict(controller=k, group=g, **s)
            for k, d in metrics.items()
            for g, s in d.items()
        ),
    )
    report = dict(
        phase=phase,
        source=source,
        python=platform.python_version(),
        start=start,
        count=n,
        limit=limit,
        files=dict(files),
        switches=sum(p["switched"] for p in pairs),
        better=sum(p["better"] for p in pairs),
        worse=sum(p["worse"] for p in pairs),
        regressions=regressions(controls, metrics["MO3.1"]),
        metrics=metrics,
    )
    save("report.json", c3.document(report))
    print(
        {k: v for k, v in report.items() if k not in ("files", "metrics")}, flush=True
    )


def verify(phase):
    r = c3.load(HERE / phase / "report.json")
    for k, v in r["files"].items():
        if c3.sha((HERE / phase / k).read_bytes()) != v:
            raise ValueError(k)
    return r


def main(mode):
    mo.main("verify")
    paths = [
        HERE / "study.py",
        HERE / "PROTOCOL.md",
        mo.LOCK,
        mo.START,
        mo.HERE / "validation/report.json",
        c3.ROOT / "tests/test_volume_switch.py",
    ]
    hashes = {str(p.relative_to(c3.ROOT)): c3.sha(p.read_bytes()) for p in paths}

    def commit():
        if c3.git("status", "--porcelain", "--", str(HERE), *hashes):
            raise ValueError("commit inputs first")
        return c3.git("rev-parse", "HEAD")

    if mode == "development" and not LOCK.exists():
        return study(mode, TRAIN, commit())
    dev = verify("development")
    policy = c3.sha(c3.wire([hashes, dev["limit"]]))
    if mode == "freeze":
        return c3.artifact(
            LOCK,
            c3.document(
                dict(source=commit(), files=hashes, policy=policy, development=dev)
            ),
            False,
        )
    lock = c3.load(LOCK)
    if (lock["files"], lock["policy"], lock["development"]) != (hashes, policy, dev):
        raise ValueError("changed inputs")
    stamp = c3.sha(LOCK.read_bytes())
    if mode == "validate":
        c3.artifact(
            START,
            c3.document(
                dict(
                    source=commit(),
                    start=5100000000 + secrets.randbelow(100000000),
                    freeze=stamp,
                )
            ),
            False,
        )
    elif mode not in ("verify", "audit"):
        raise ValueError(mode)
    d = c3.load(START)
    if d["freeze"] != stamp:
        raise ValueError("freeze")
    if mode == "audit":
        study("development", TRAIN, dev["source"], audit=True)
    if mode != "verify":
        study("validation", d["start"], d["source"], dev["limit"], mode == "audit")
    report = verify("validation")
    if (report["source"], report["limit"], report["start"], report["count"]) != (
        d["source"],
        dev["limit"],
        d["start"],
        512,
    ):
        raise ValueError("validation")
    print(report["regressions"])


if __name__ == "__main__":
    main(sys.argv[1])
