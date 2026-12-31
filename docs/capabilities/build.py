"""Bundle the reviewed CSV and one paired example per condition for offline browsing."""

import csv
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1] / "experiments/mobile_order/v1"


C1 = HERE.parents[1] / "experiments/capabilities/v1"


def verified(path, digest):
    raw = gzip.decompress(path.read_bytes())
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(path)
    return [json.loads(line) for line in raw.splitlines()]


def trials(ids):
    sys.path.insert(0, str(HERE.parents[1]))
    from experiments.capabilities.v1.study import matrix
    from experiments.capabilities.v1.evidence import export, evidence
    from experiments.capabilities.v1.cases import samples

    results = C1 / "validation"
    frozen = json.loads((C1 / "freeze.json").read_text())["snapshot"]
    for path, digest in frozen["files"].items():
        assert (
            hashlib.sha256((HERE.parents[1] / path).read_bytes()).hexdigest() == digest
        )
    chosen = frozen["selected"]
    manifest = json.loads((results / "report.json").read_text())
    seed = manifest["start"]
    cases = samples(seed)
    with (C1 / "parameters.csv").open() as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    assert set(rows) == ids
    for row in matrix("c0", chosen):
        assert rows[row["id"]] == {k: str(v) for k, v in row.items()}
    assert export() == (C1 / "compatibility.csv").read_text()
    for e in evidence():
        rows[e["id"]]["cross"] = e
    for key, c in cases.items():
        rows[key]["inputs"] = {
            mode: c.input(mode) for mode in ("normal", "fault", "missing")
        }
    jobs = {}
    for name in ("c0", chosen):
        info = manifest["versions"][name]
        for event in verified(results / (name + ".jsonl.gz"), info["sha256"]):
            if event["seed"] != seed:
                continue
            rows[event["id"]].setdefault(name, {})[event["mode"]] = event
        flows = json.loads((results / ("flows-" + name + ".json")).read_text())
        replay = verified(results / ("flows-" + name + ".jsonl.gz"), flows["sha256"])
        jobs[name] = flows["results"]
        for r in replay:
            if r["seed"] in (seed, seed + 1):
                jobs[name][r["job"] + "/" + r["mode"]].setdefault(
                    "examples", []
                ).append(r)
    return dict(
        seed=seed, selected=chosen, rows=rows, jobs=jobs, versions=manifest["versions"]
    )


def active(ids):
    sys.path.insert(0, str(HERE.parents[1]))
    from experiments.capabilities.v2.run import (
        export,
        logs,
        frozen,
        load,
        HERE as archive,
    )
    from experiments.capabilities.v2.jobs import LABELS
    from experiments.capabilities.v2.measure import table

    chosen = frozen()
    report = load(archive / "validation/report.json")
    assert (archive / "coverage.csv").read_text() == export(chosen)
    with (archive / "coverage.csv").open() as f:
        coverage = {x["id"]: x for x in csv.DictReader(f)}
    assert (archive / "measurements.csv").read_text() == table()
    with (archive / "measurements.csv").open() as f:
        measures = {x["id"]: x for x in csv.DictReader(f)}
    assert set(measures) == ids
    samples = {}
    controls = {"fault": {}, "missing": {}}
    for row in logs(chosen, True):
        mode = row["mode"]
        if mode in controls:
            controls[mode][row["expected"]] = row["event"]
        elif mode == "normal":
            samples.setdefault(row["job"], row)
        elif mode in ("late", "timeout", "double"):
            samples.setdefault(mode, row)
    assert {e["id"] for job in LABELS for e in samples[job]["trace"]} == ids
    assert all(set(x) == ids for x in controls.values()) and set(coverage) == ids
    return dict(
        jobs=LABELS,
        records=samples,
        controls=controls,
        coverage=coverage,
        measures=measures,
        seed=report["start"],
        scores=report["versions"][chosen]["metrics"],
    )


def bundle():
    sys.path.insert(0, str(HERE.parents[1]))
    from docs.capabilities.paired import bundle as comparisons

    with (HERE / "actions.csv").open(encoding="utf-8-sig") as data:
        actions = list(csv.DictReader(data))
    ids = {a["id"] for a in actions}
    assert len(ids) == len(actions)
    for row in actions:
        assert all(row.values()) and re.fullmatch(r"[A-Z]+\d\d", row["id"])
        path, _, fragment = row["source"].partition("#")
        target = HERE / path
        assert target.is_file() and (
            not fragment or f'id="{fragment}"' in target.read_text()
        ), target
    frozen = json.loads((RUN / "freeze.json").read_text())
    results = {}
    for name in frozen["selected"]:
        info = json.loads((RUN / f"validation/{name}.json").read_text())
        raw = gzip.decompress((RUN / f"validation/{name}.jsonl.gz").read_bytes())
        assert hashlib.sha256(raw).hexdigest() == info["sha256"]
        cases = {}
        for line in raw.splitlines():
            row = json.loads(line)
            assert all(command[0] in ids for command, _ in row["trace"])
            if row["seed"] == info["start"]:
                cases[row["group"]] = row
        assert set(cases) == set(info["groups"])
        results[name] = {"cases": cases, "metrics": info["metrics"]}
    return {
        "active": active(ids),
        "comparison": comparisons(ids),
        "trials": trials(ids),
        "actions": actions,
        "versions": frozen["selected"],
        "results": results,
    }


if __name__ == "__main__":
    text = json.dumps(bundle(), ensure_ascii=False, separators=(",", ":"))
    (HERE / "records.js").write_text("const records = " + text + ";\n", encoding="utf8")
