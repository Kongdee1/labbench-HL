"""Write-once H3 evidence with an archived H2 control and new paired restarts."""

from contextlib import ExitStack
import gzip
import json
from pathlib import Path
import platform
import secrets
import sqlite3
import sys
from tempfile import TemporaryDirectory

from ...capabilities.v3 import run as c3
from ..v2 import study as h2
from .routing import EXTRA, workers
from .judge import review

HERE = Path(__file__).resolve().parent
LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"


def sources():
    h2.main("verify")
    paths = [
        *sorted(HERE.glob("*.py")),
        HERE / "PROTOCOL.md",
        c3.ROOT / "tests/test_spares.py",
        h2.LOCK,
        h2.START,
        *[h2.HERE / p / "report.json" for p in ("development", "validation")],
    ]
    return {str(p.relative_to(c3.ROOT)): c3.sha(p.read_bytes()) for p in paths}


def clean():
    if c3.git("status", "--porcelain", "--", str(HERE), *sources()):
        raise ValueError("commit inputs first")
    return c3.git("rev-parse", "HEAD")


def previous(phase):
    refs = {ref["order"]: ref for _, pairs in h2.paired(phase) for _, ref in pairs}
    with gzip.open(h2.HERE / phase / "controls.jsonl.gz") as stream:
        for line in stream:
            row = json.loads(line)
            refs[row["order"]] = row
    with gzip.open(h2.HERE / phase / "batches.jsonl.gz") as stream:
        for line in stream:
            prior = json.loads(line)
            if not prior["ok"]:
                raise ValueError("failed control")
            jobs = [
                {k: r[k] for k in ("seed", "target", "multiplier", "fault")}
                for r in prior["rows"]
            ]
            yield prior, jobs, [refs[r["order"]] for r in prior["rows"]]


def totals(batches):
    rows = [r for b in batches for r in b["rows"]]
    blocked = [r for r in rows if r["h2_stop"] == "blocked"]
    return dict(
        batches=len(batches),
        orders=len(rows),
        failed=sum(bool(b["issues"]) for b in batches),
        h1_closed=sum(r["h1_closed"] for r in rows),
        h2_closed=sum(r["h2_closed"] for r in rows),
        closed=sum(r["closed"] for r in rows),
        stopped=sum(r["stop"] not in ("", "blocked") for r in rows),
        blocked=sum(r["stop"] == "blocked" for r in rows),
        previously_blocked=len(blocked),
        recovered=sum(r["closed"] for r in blocked),
        at_b=sum(r["slot"] == "B" for r in rows),
        at_c=sum(r["slot"] == "C" for r in rows),
        starts=sum(r["starts"] for r in rows),
        ticks=sum(b["makespan"] for b in batches),
        h2_ticks=sum(b["h2_ticks"] for b in batches),
    )


def run(phase, start, count, commit, audit=False):
    folder = HERE / phase
    data = []
    controls = []
    with ExitStack() as stack:
        play, step = stack.enter_context(workers())

        def trial(prior, jobs, refs, k, case):
            with TemporaryDirectory() as tmp:
                jobs = play(Path(tmp) / "simulation", jobs, k, case)
                result = review(jobs, refs, prior, case, k)
            result.update(group=prior["group"], batch=prior["batch"])
            data.append(result)
            if result["issues"]:
                print(case, prior["batch"], result["issues"], flush=True)

        for prior, jobs, refs in previous(phase):
            for k in (1, 2):
                trial(prior, jobs, refs, k, prior["scene"])
            if prior["batch"] % 40 == 0:
                print(phase, prior["batch"], flush=True)
        baseline, _ = stack.enter_context(h2.workers())
        for i in range(count):
            jobs = h2.work(start + 4 * i, i % 2 == 0)
            refs = h2.control(step, jobs)
            with TemporaryDirectory() as tmp:
                original = h2.review(baseline(Path(tmp) / "h2", jobs, "blackout"), refs)
                if not original["ok"]:
                    raise ValueError(original["issues"])
            original.update(group="new", batch=i + 1)
            controls.append(dict(h1=refs, h2=original))
            for scene in EXTRA:
                trial(original, jobs, refs, 2 if scene == "third" else 1, scene)
    groups = {}
    for b in data:
        group = (
            b["group"] + str(b["width"])
            if b["group"] in ("regular", "mixed")
            else b["scene"]
        )
        groups.setdefault((group, b["spares"]), []).append(b)
    files = {}

    def save(name, blob):
        files[name] = c3.artifact(folder / name, blob, audit)

    for name, records in (("batches", data), ("controls", controls)):
        save(
            name + ".jsonl.gz",
            gzip.compress(b"".join(c3.wire(r) + b"\n" for r in records), mtime=0),
        )
    save(
        "orders.csv",
        c3.csv_bytes(
            dict(
                batch=b["batch"],
                group=b["group"],
                scene=b["scene"],
                spares=b["spares"],
                **r,
            )
            for b in data
            for r in b["rows"]
        ),
    )
    save(
        "scores.csv",
        c3.csv_bytes(
            dict(group=k, spares=n, **totals(v)) for (k, n), v in groups.items()
        ),
    )
    report = dict(
        source=commit,
        phase=phase,
        start=start,
        count=count,
        python=platform.python_version(),
        sqlite=sqlite3.sqlite_version,
        files=dict(files),
        policy=h2.old.snapshot()["policy"],
        overall=totals(data),
    )
    save("report.json", c3.document(report))
    print(report["overall"], flush=True)


def verify(phase):
    report = c3.load(HERE / phase / "report.json")
    for k, v in report["files"].items():
        if c3.sha((HERE / phase / k).read_bytes()) != v:
            raise ValueError(k)
    return report


def main(mode):
    files = sources()
    if mode == "development" and not LOCK.exists():
        return run(mode, 77500, 2, clean())
    dev = verify("development")
    if mode == "freeze":
        if dev["overall"]["failed"]:
            raise ValueError("development issues")
        return c3.artifact(
            LOCK,
            c3.document(
                dict(
                    files=files,
                    development=dev,
                    source=clean(),
                    policy=c3.sha(c3.wire(files)),
                )
            ),
            False,
        )
    lock = c3.load(LOCK)
    if (
        files != lock["files"]
        or dev != lock["development"]
        or lock["policy"] != c3.sha(c3.wire(files))
    ):
        raise ValueError("H3 changed")
    stamp = c3.sha(LOCK.read_bytes())
    if mode == "validate":
        c3.artifact(
            START,
            c3.document(
                dict(
                    source=clean(),
                    start=4700000000 + secrets.randbelow(100000000),
                    freeze=stamp,
                )
            ),
            False,
        )
    elif mode not in ("audit", "verify"):
        raise ValueError(mode)
    d = c3.load(START)
    if d["freeze"] != stamp:
        raise ValueError("lock")
    if mode == "audit":
        run("development", 77500, 2, dev["source"], True)
    if mode != "verify":
        run("validation", d["start"], 12, d["source"], mode == "audit")
    v = verify("validation")
    if (v["source"], v["start"], v["count"]) != (d["source"], d["start"], 12):
        raise ValueError("validation")
    print(v["overall"])


if __name__ == "__main__":
    main(sys.argv[1])
