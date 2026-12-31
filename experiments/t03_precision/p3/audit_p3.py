"""Check ordered, paired archives, then summarize every assigned trial."""

import base64
import csv
import gzip
import hashlib
import io
import json
from collections import Counter
from math import ceil
from statistics import mean
from PIL import Image
from experiment import (
    HERE,
    ARMS,
    TEST,
    FAULTS,
    CHECKS,
    check,
    execute,
    scenario,
    sha,
    frozen,
    Guard,
    window,
)
from analyze import summary, lower
from panel import read


def load(name, groups):
    dev = name == "development"
    path = (HERE if dev else HERE / "archive") / name
    info = json.loads(path.with_suffix(".json").read_text())
    data = gzip.decompress(path.with_suffix(".csv.gz").read_bytes())
    assert hashlib.sha256(data).hexdigest() == info["sha256"]
    if not dev:
        assert info["manifest"] == sha(HERE / "manifest.json")
        replay = json.loads((HERE / "replay" / (name + ".json")).read_text())
        assert all(info[k] == replay[k] for k in ("rows", "manifest", "sha256"))
    rows = list(csv.DictReader(io.StringIO(data.decode())))
    assert len(rows) == info["rows"] == sum(groups.values()) * len(ARMS)
    assignments = (
        (g, str(i), a) for g, n in groups.items() for i in range(n) for a in ARMS
    )
    for r, key in zip(rows, assignments, strict=True):
        assert (r["group"], r["index"], r["arm"]) == key
    for j in range(0, len(rows), 3):
        assert len({(r["target"], r["water"]) for r in rows[j : j + 3]}) == 1
    return {a: rows[i :: len(ARMS)] for i, a in enumerate(ARMS)}


def errors(values):
    values = sorted(abs(x) for x in values)
    return dict(
        n=len(values),
        mae=mean(values),
        p95=values[ceil(0.95 * len(values)) - 1],
        maximum=max(values),
    )


def details(rows):
    x = summary(rows)
    x["veto"] = Counter(r["veto"] for r in rows if r["veto"])
    x["exposed"] = sum(int(r["active"]) for r in rows)
    x["false_upper99"] = (
        1 - lower(len(rows), len(rows)) if x["false_accept"] == 0 else None
    )
    x["diagnoses"] = Counter(r["flags"] or "within" for r in rows if r["ok"] == "0")
    return x


def summarize(data, groups):
    result = {}
    for g in groups:
        split = {a: [r for r in data[a] if r["group"] == g] for a in ARMS}
        result[g] = {a: details(split[a]) for a in ARMS}
        result[g]["paired"] = Counter(
            x["ok"] + y["ok"] for x, y in zip(split["p21"], split["p3"], strict=True)
        )
    return result


def optical(data):
    result = {}
    for a in ARMS:
        result[a] = {}
        for w, name in [("1", "water"), ("0", "beads")]:
            rows = [r for r in data[a] if r["water"] == w]
            err = errors(
                (int(r["optical"]) - int(r["error"]) - int(r["target"])) / 1000
                for r in rows
                if r["optical"]
            )
            err["missing"] = len(rows) - err["n"]
            if a != "p21":
                err["density"] = errors(float(r["density_error"]) for r in rows)
            result[a][name] = err
    return result


def png(mode, size, raw):
    buf = io.BytesIO()
    Image.frombytes(mode, size, raw).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def trace(root, reserve, row):
    g, i = row["group"], int(row["index"])
    s = scenario(root, g, i)
    frames = []
    out = execute(s, g, "p3", reserve, frames)
    assert all(("" if val is None else str(val)) == row[k] for k, val in out.items())
    guard = Guard(s.target, s.water, reserve, frames[0][3])
    steps = []
    for panel, side, strip, ref, action, truth, opt, gap, t in frames:
        assert guard.step(panel, window(side, s.water), strip) == action
        assert guard.optical == opt and guard.gap == gap
        steps.append(
            dict(
                panel=png("RGB", (76, 60), panel),
                side=png("RGB", (96, 240), side),
                strip=png("L", (896, 224), strip) if strip else None,
                act=action,
                truth=truth,
                opt=opt,
                gap=gap,
                time=round(t, 2),
                meter=read(panel),
            )
        )
    return dict(
        group=g,
        index=i,
        target=s.target,
        water=s.water,
        ref=png("RGB", (76, 60), ref),
        rho=guard.rho,
        frames=steps,
        outcome=out["outcome"],
        veto=out["veto"],
        false_accept=out["false_accept"],
    )


def generate():
    plan = check()
    test = load("test", TEST)
    faults = load("faults", FAULTS)
    dev = load("development", CHECKS)
    stats = dict(
        test=summarize(test, TEST),
        faults=summarize(faults, FAULTS),
        development=summarize(dev, CHECKS),
        total={a: details(test[a]) for a in ARMS},
        optical=optical(test),
    )
    (HERE / "metrics.json").write_text(json.dumps(stats, indent=2) + "\n")

    def first(g, field=None):
        dataset = test if g in TEST else faults
        return next(
            r
            for r in dataset["p3"]
            if r["group"] == g and (not field or r[field] == "1")
        )

    cases = [
        first(g)
        for g in (
            "late5",
            "late10",
            "pulse2_5",
            "pulse3_10",
            "beads5",
            "beads10",
            *TEST,
            "late120",
            "blocked",
        )
    ]
    cases += [
        first("late2", "false_accept"),
        first("combined", "false_accept"),
        next(r for r in faults["p3"] if r["group"] == "correlated_beads" and r["veto"]),
    ]
    for reason in ("budget", "reject"):
        failure = next((r for r in test["p3"] if r["outcome"] == reason), None)
        if failure:
            cases.append(failure)
    reserve = frozen()["reserve"]
    examples = [trace(plan["root"], reserve, r) for r in cases]
    (HERE / "examples.json").write_text(
        json.dumps(examples, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    generate()
