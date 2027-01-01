"""Paired, deterministic dry work orders with immutable original and replay modes."""

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import sys
import platform
import json
import csv
import gzip
import secrets
import subprocess
import statistics
import math
import io
from collections import Counter

from .jobs import execute, record, catalog, ACTIONS, DOMAINS, TABLE
from .station import channel, HERE, ROOT, POLICY, VERSIONS, wire

DEV = 42000
LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"


def load(p):
    return json.loads(p.read_bytes())


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def store(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("x") as f:
        json.dump(x, f, ensure_ascii=False, indent=2)
        f.write("\n")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def source():
    c1 = ROOT / "policies/capabilities_v1"
    files = [
        TABLE,
        POLICY,
        HERE.parent / "v1/judges.py",
        HERE / "PROTOCOL.md",
        *sorted(c1.glob("*.py")),
    ]
    files.extend(
        HERE / f"{stem}.py"
        for stem in (
            "jobs",
            "station",
            "mechanisms",
            "quantity",
            "room",
            "run",
            "journal",
        )
    )
    return {str(f.relative_to(ROOT)): sha(f) for f in files}


def cases():
    for name in ("tooling", "granular", "recovery"):
        yield name, {}, "normal", ""
    for release in (3, 6, 7, 100):
        yield (
            "room",
            {"release": release},
            "normal" if release == 3 else "late" if release == 6 else "timeout",
            "DEV03" if release > 6 else "",
        )
    for target in (150, 200, 350, 420):
        for multiplier in (1, 2):
            yield (
                "volume",
                dict(target=target, multiplier=multiplier),
                "normal" if multiplier == 1 else "double",
                "",
            )
    for key, job in ACTIONS.items():
        yield job, {}, "fault", key
        yield job, {}, "missing", key


def batch(args):
    version, seeds, archive = args
    rows = []
    examples = []
    with channel(version) as step:
        for seed in seeds:
            for name, opts, kind, expected in cases():
                params = {kind: expected} if kind in ("fault", "missing") else {}
                work = execute(step, name, seed, **params, **opts)
                result = record(work, expected, kind)
                row = dict(**result)
                if name == "volume" and kind in ("normal", "double"):
                    row.update(
                        factor=work["state"]["factor"],
                        retained=work["state"]["retained_ul"],
                    )
                if kind == "normal":
                    row["used"] = dict(Counter(e["id"] for e in work["trace"]))
                rows.append(row)
                if seed == archive:
                    if kind in ("fault", "missing"):
                        examples.append(
                            dict(mode=kind, expected=expected, event=work["trace"][-1])
                        )
                    else:
                        examples.append(dict(mode=kind, **work))
    return rows, examples


def stats(rows):
    by = {}
    for kind in ("normal", "late", "double", "timeout", "fault", "missing"):
        selected = [r for r in rows if r["mode"] == kind]
        by[kind] = dict(
            n=len(selected),
            passed=sum(r["ok"] for r in selected),
            failures=dict(
                Counter(r["stop"] or "invalid" for r in selected if not r["ok"])
            ),
        )
        if kind in ("normal", "double"):
            values = [
                r["error_ul"]
                for r in selected
                if r["job"] == "volume" and r["error_ul"] is not None
            ]
            absolute = sorted(map(abs, values))
            if values:
                by[kind].update(
                    volume_n=len(values),
                    volume_ok=sum(abs(x) <= 2 for x in values),
                    mean_error_ul=statistics.mean(values),
                    p95_abs_ul=absolute[math.ceil(len(values) * 0.95) - 1],
                    median_abs_ul=statistics.median(absolute),
                )
    return by


def ordering(metrics):
    faults = sum(
        metrics[k]["n"] - metrics[k]["passed"] for k in ("timeout", "fault", "missing")
    )
    completions = sum(metrics[k]["passed"] for k in ("normal", "late", "double"))
    return (
        faults,
        -completions,
        sum(metrics[k]["p95_abs_ul"] for k in ("normal", "double")),
    )


def bundle(folder, name, records, replay):
    raw = b"".join(wire(row) + b"\n" for row in records)
    p = folder / f"{name}.jsonl.gz"
    if replay:
        if gzip.decompress(p.read_bytes()) != raw:
            raise ValueError("trace mismatch " + name)
    else:
        with p.open("xb") as f:
            f.write(gzip.compress(raw, compresslevel=6, mtime=0))
    return sha256(raw).hexdigest()


def run(phase, start, count, versions, replay):
    folder = HERE / phase
    folder.mkdir(exist_ok=True)
    report = dict(
        start=start, count=count, versions={}, python=platform.python_version()
    )
    if len(ACTIONS) != 97:
        raise ValueError("action register")
    seeds = list(range(start, start + count))
    chunks = [seeds[i : i + 4] for i in range(0, count, 4)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for name in versions:
            rows, examples = [], []
            for batch_rows, batch_examples in pool.map(
                batch, [(name, g, start) for g in chunks]
            ):
                rows.extend(batch_rows)
                examples.extend(batch_examples)
            summary = stats(rows)
            print(phase, name, ordering(summary), flush=True)
            report["versions"][name] = dict(
                metrics=summary,
                sha256=bundle(folder, name, rows, replay),
                example_sha256=bundle(folder, "examples-" + name, examples, replay),
            )
    if phase == "development":
        report["chosen"] = min(
            versions, key=lambda k: ordering(report["versions"][k]["metrics"])
        )
    if replay:
        if load(folder / "report.json") != report:
            raise ValueError("scores do not match")
    else:
        store(folder / "report.json", report)
    return report


def frozen():
    content = load(LOCK)
    if content["files"] != source() or content["development"] != sha(
        HERE / "development/report.json"
    ):
        raise ValueError("inputs changed since freeze")
    return content["chosen"]


def logs(name, examples=False):
    base = HERE / "validation"
    info = load(base / "report.json")["versions"][name]
    data = gzip.decompress(
        (base / (("examples-" if examples else "") + name + ".jsonl.gz")).read_bytes()
    )
    if sha256(data).hexdigest() != info["example_sha256" if examples else "sha256"]:
        raise ValueError("log checksum")
    return [json.loads(line) for line in data.splitlines()]


def export(name):
    rows = logs(name)
    examples = logs(name, True)
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        [
            "id",
            "action",
            "job",
            "normal_pass",
            "normal_n",
            "invocations",
            "fault_stop",
            "missing_stop",
            "injections_per_kind",
            "reason",
            "missing_field",
            "example_seed",
        ]
    )
    for key, title in catalog().items():
        jobs = [r for r in rows if r["mode"] == "normal" and r["job"] == ACTIONS[key]]
        faults = [r for r in rows if r["mode"] == "fault" and r["expected"] == key]
        missing = [r for r in rows if r["mode"] == "missing" and r["expected"] == key]
        source = next(
            r for r in examples if r["mode"] == "normal" and r["job"] == ACTIONS[key]
        )
        fields = next(e["inputs"] for e in source["trace"] if e["id"] == key)
        removed = next(
            r["event"]["inputs"]
            for r in examples
            if r["mode"] == "missing" and r["expected"] == key
        )
        if len(faults) != len(missing) or not faults:
            raise ValueError("missing tests for " + key)
        writer.writerow(
            [
                key,
                title,
                ACTIONS[key],
                sum(r["ok"] and key in r["used"] for r in jobs),
                len(jobs),
                sum(r["used"].get(key, 0) for r in jobs),
                sum(r["ok"] for r in faults),
                sum(r["ok"] for r in missing),
                len(faults),
                "|".join(sorted(set(r["reason"] for r in faults))),
                "|".join(sorted(set(fields) - set(removed))),
                source["seed"],
            ]
        )
    return output.getvalue()


def main(action):
    if not __debug__:
        raise RuntimeError("assertions required")
    if action == "development":
        if LOCK.exists():
            raise FileExistsError(LOCK)
        run(action, DEV, 8, VERSIONS, False)
    elif action == "freeze":
        files = source()
        if git(
            "status",
            "--porcelain",
            "--",
            *files,
            "experiments/capabilities/v2/development",
        ):
            raise RuntimeError("commit before freeze")
        dev = HERE / "development/report.json"
        policies = {
            k: sha256(wire([sha(POLICY), v, files])).hexdigest()
            for k, v in VERSIONS.items()
        }
        store(
            LOCK,
            dict(
                files=files,
                source=git("rev-parse", "HEAD"),
                versions=VERSIONS,
                hashes=policies,
                development=sha(dev),
                chosen=load(dev)["chosen"],
            ),
        )
    elif action in ("validate", "audit"):
        name = frozen()
        replay = action == "audit"
        if not replay:
            if git("status", "--porcelain", "--", str(LOCK)):
                raise RuntimeError("uncommitted freeze")
            store(
                START,
                dict(
                    start=2_000_000_000 + secrets.randbelow(100000000),
                    freeze=sha(LOCK),
                    commit=git("rev-parse", "HEAD"),
                ),
            )
        else:
            run("development", DEV, 8, VERSIONS, True)
        start = load(START)
        if start["freeze"] != sha(LOCK):
            raise ValueError("wrong start")
        run("validation", start["start"], 32, dict.fromkeys(["fixed", name]), replay)
        table = export(name)
        if replay:
            if table != (HERE / "coverage.csv").read_text():
                raise ValueError("coverage mismatch")
        else:
            with (HERE / "coverage.csv").open("x") as f:
                f.write(table)
        print(name, "verified", len(ACTIONS), {k: len(v) for k, v in DOMAINS.items()})
    else:
        raise ValueError("development, freeze, validate or audit")


if __name__ == "__main__":
    main(sys.argv[1])
