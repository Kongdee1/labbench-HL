"""Write-once public experiment phases and deterministic, read-only verification."""

from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
import io
import json
import platform
import secrets
import sys

from ..v1.study import files as single_sources, MODES, sha
from ..v2.jobs import ACTIONS, catalog
from ..v2.run import git, load, source as job_sources, frozen as c2_frozen
from ..v2.station import ROOT, wire, fingerprint
from .channel import HERE, POLICY, AUDIT
from .trials import batch, summary, drift_table, VERSIONS
from .search import DEV, search
from .challenges import CHECKS

LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"


def sources():
    if c2_frozen() != "combined":
        raise ValueError("C2 baseline changed")
    inputs = [
        HERE / "PROTOCOL.md",
        *sorted(HERE.glob("*.py")),
        *sorted(POLICY.parent.glob("*.py")),
    ]
    return {
        **single_sources(),
        **job_sources(),
        **{str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in inputs},
    }


def artifact(path, raw, audit):
    if audit:
        if path.read_bytes() != raw:
            raise ValueError(f"mismatch: {path}")
    else:
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    return sha(raw)


def document(data):
    return (
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    ).encode()


def csv_bytes(rows):
    rows = list(rows)
    stream = io.StringIO()
    out = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return stream.getvalue().encode()


def matrix(records):
    unit = defaultdict(int)
    jobs = defaultdict(int)
    checks = defaultdict(list)
    for r in records["units"]:
        unit[r["id"], r["version"], r["mode"]] += int(r["ok"])
    for r in records["orders"]:
        if r["mode"] == "normal":
            for key in r["used"]:
                jobs[key, r["version"], "normal"] += int(r["ok"])
                jobs[key, r["version"], "n"] += 1
        if r["mode"] in ("fault", "missing"):
            jobs[r["expected"], r["version"], r["mode"]] += int(r["ok"])
    for r in records["checks"]:
        checks[r["id"]].append(r)
    for key, title in catalog().items():
        pairs = checks[key]
        row = dict(
            id=key,
            action=title,
            job=ACTIONS[key],
            scope="receipt" if key in AUDIT else "policy",
            challenge=CHECKS[key][0],
            seeds=len({r["seed"] for r in pairs}),
            occurrences=len(pairs),
        )
        for version in VERSIONS:
            for mode in MODES:
                row[version + "_unit_" + mode] = unit[key, version, mode]
                row[version + "_job_" + mode] = jobs[key, version, mode]
            row[version + "_jobs"] = jobs[key, version, "n"]
            row[version + "_control"] = sum(
                r[version]["control"] == "accept" for r in pairs
            )
            for field in ("accept", "stop", "error"):
                row[version + "_" + field] = sum(
                    r[version]["changed"] == field for r in pairs
                )
        row["reason"] = "|".join(sorted({r["C3"]["reason"] for r in pairs}))
        yield row


def regressions(records):
    """Compare paired rows. Aggregates alone can hide losses on individual starts."""
    for name in ("units", "orders", "drift", "plans"):
        old, new = ([r for r in records[name] if r["version"] == v] for v in VERSIONS)
        for a, b in zip(old, new, strict=True):
            if any(
                a.get(k) != b.get(k)
                for k in (
                    "seed",
                    "job",
                    "index",
                    "id",
                    "input_sha256",
                    "settings",
                    "mode",
                    "expected",
                    "drift",
                    "retained",
                )
            ):
                raise ValueError("unpaired " + name)
            if name == "plans":
                if b["switches"] > a["switches"] or b["seconds"] > a["seconds"]:
                    yield dict(group=name, before=a, after=b)
            elif a["ok"] and not b["ok"]:
                yield dict(group=name, before=a, after=b)
    for r in records["checks"]:
        if r["C3"]["control"] != "accept" or r["C3"]["changed"] != "stop":
            yield dict(group="checks", row=r)


def run(phase, start, count, tuning, audit=False):
    folder = HERE / phase
    checksums = {}

    def put(name, data):
        checksums[name] = artifact(folder / name, data, audit)

    if phase == "development":
        trials = search()
        tuning = trials["chosen"]
        put("search.json.gz", gzip.compress(wire(trials), mtime=0))
        rows = [
            {k: v for k, v in r.items() if k != "orders"} for r in trials["versions"]
        ]
        put("ranking.json", document(rows))
    records = defaultdict(list)
    chunks = [
        (list(range(i, min(i + 4, start + count))), tuning)
        for i in range(start, start + count, 4)
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for result in pool.map(batch, chunks):
            for name, items in result.items():
                records[name].extend(items)
    for name, items in records.items():
        put(
            name + ".jsonl.gz",
            gzip.compress(b"".join(wire(r) + b"\n" for r in items), mtime=0),
        )
    put("actions.csv", csv_bytes(matrix(records)))
    put("volumes.csv", csv_bytes(drift_table(records)))
    losses = list(regressions(records))
    put("exceptions.json", document(losses))
    data = dict(
        python=platform.python_version(),
        start=start,
        count=count,
        tuning=tuning,
        scores=summary(records),
        exceptions=len(losses),
        files=checksums,
    )
    artifact(folder / "report.json", document(data), audit)
    print(
        phase,
        tuning,
        len(losses),
        "exceptions",
        data["scores"]["planning_pairs"],
        flush=True,
    )


def snapshot():
    path = HERE / "development/report.json"
    report = load(path)
    files = sources()
    tuning = report["tuning"]
    for name, digest in report["files"].items():
        if sha((path.parent / name).read_bytes()) != digest:
            raise ValueError(name)
    return dict(
        files=files,
        development=sha(path.read_bytes()),
        tuning=tuning,
        policy=fingerprint(
            [tuning, {k: v for k, v in files.items() if k.startswith("policies/")}]
        ),
    )


def frozen():
    snap = load(LOCK)["snapshot"]
    if snapshot() != snap:
        raise ValueError("C3 frozen inputs changed")
    return snap["tuning"]


def verified_report():
    tuning = frozen()
    start = load(START)
    report = load(START.parent / "report.json")
    if (
        start["freeze"] != sha(LOCK.read_bytes())
        or start["start"] != report["start"]
        or tuning != report["tuning"]
    ):
        raise ValueError("wrong validation")
    for name, digest in report["files"].items():
        if sha((START.parent / name).read_bytes()) != digest:
            raise ValueError(name)
    return report


def committed():
    if git("status", "--porcelain", "--", *sources(), str(HERE), str(POLICY.parent)):
        raise ValueError("commit C3 inputs first")
    return git("rev-parse", "HEAD")


def main(mode):
    if not __debug__:
        raise ValueError("assertions required")
    if mode == "development":
        if LOCK.exists():
            raise FileExistsError(LOCK)
        committed()
        run(mode, DEV, 8, None)
    elif mode == "freeze":
        artifact(LOCK, document(dict(source=committed(), snapshot=snapshot())), False)
    elif mode in ("validate", "audit"):
        tuning = frozen()
        replay = mode == "audit"
        if replay:
            verified_report()
            run("development", DEV, 8, None, True)
        else:
            descriptor = dict(
                commit=committed(),
                freeze=sha(LOCK.read_bytes()),
                start=3000000000 + secrets.randbelow(100000000),
            )
            artifact(START, document(descriptor), False)
        start = load(START)
        if start["freeze"] != sha(LOCK.read_bytes()):
            raise ValueError("different freeze")
        run("validation", start["start"], 32, tuning, replay)
        verified_report()
    else:
        raise ValueError("development | freeze | validate | audit")


if __name__ == "__main__":
    main(sys.argv[1])
