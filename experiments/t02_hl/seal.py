"""Freeze exclusively on development data, then draw independent public splits."""

import argparse
import csv
import json
import secrets

from .analyze import read_scores
from .run import (
    DEV,
    FILES,
    GROUP,
    HERE,
    SIZES,
    checked,
    digest,
    draw,
    fingerprints,
    git,
    program,
    runtime,
    source,
    stats,
    write_json,
)

PIN = HERE / "freeze.json"
DRAW = HERE / "draws.json"
LOCKED = FILES + [
    "experiments/t02_hl/" + f
    for f in (
        "seal.py",
        "analyze.py",
        "feedback.py",
        "windows.py",
        "timing.py",
        "replay.py",
        "tally.py",
    )
]


def rank(info):
    return (info["violations"], -info["worst"], -info["successes"], info["steps"])


def choose(results):
    return {
        "A": "h0",
        "B": min(["h0", "b1", "b2", "b3", "b4"], key=lambda v: rank(results[v])),
        "C": min(["h0", "h1", "h2", "h3", "h4"], key=lambda v: rank(results[v])),
    }


def selection():
    files = fingerprints(LOCKED)
    env = runtime()
    programs = {v: program(source(v)) for v in DEV}
    results = {}
    for v in DEV:
        path = HERE / "dev" / v
        m = json.loads(checked(path / "manifest.json"))
        if not (
            m["split"] == "dev"
            and m["groups"] == list(GROUP)
            and m["ids"] == draw("dev", 20261231)
            and m["environment"] == env
            and m["programs"] == {v: programs[v]}
            and m["workers"] <= 8
            and m["files"] == {p: files[p] for p in FILES}
        ):
            raise ValueError(f"Development input mismatch for {v}")
        scores = path / "scores.csv"
        checksum = digest(checked(scores))
        parsed = read_scores(scores, [v], SIZES["dev"])
        if any(set(cases) != set(m["ids"]) for cases in parsed.values()):
            raise ValueError("Wrong starts")
        with scores.open() as file:
            rows = list(csv.DictReader(file))
        for r in rows:
            for k in ("success", "steps"):
                r[k] = int(r[k])
        s = stats(rows)
        if s != json.loads(checked(path / "summary.json"))["scores"][v]:
            raise ValueError("Disagreeing score summaries")
        results[v] = dict(
            dev_commit=m["commit"],
            scores_sha256=checksum,
            successes=sum(r["ok"] for r in s.values()),
            worst=min(r["ok"] for r in s.values()),
            violations=sum(r["violations"] for r in s.values()),
            steps=sum(r["steps"] for r in s.values()),
        )
    return dict(
        files=files,
        environment=env,
        programs=programs,
        development=results,
        selected=choose(results),
    )


def frozen():
    pin = json.loads(checked(PIN))
    if pin != selection():
        raise ValueError("Freeze no longer matches")
    return pin


def new_draws():
    frozen()
    batches = {}
    for split in ("validation", "final"):
        root = secrets.randbits(64)
        batches[split] = dict(root=root, ids=draw(split, root))
    return dict(
        frozen_at=git("rev-parse", "HEAD"),
        freeze_sha256=digest(checked(PIN)),
        batches=batches,
    )


def verify(split):
    if split not in ("validation", "final"):
        raise ValueError("Expected post-freeze split")
    pin = frozen()
    data = json.loads(checked(DRAW))
    if data["freeze_sha256"] != digest(checked(PIN)):
        raise ValueError("Draw does not refer to this freeze")
    seen = set(draw("dev", 20261231))
    for stage in ("validation", "final"):
        b = data["batches"][stage]
        if b["ids"] != draw(stage, b["root"]) or seen.intersection(b["ids"]):
            raise ValueError("Draw integrity failure")
        seen.update(b["ids"])
    return (
        list(dict.fromkeys(pin["selected"].values())),
        data["batches"][split]["ids"],
        pin["files"],
        pin["environment"],
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("step", choices=["freeze", "draw"])
    if cli.parse_args().step == "freeze":
        if DRAW.exists():
            raise ValueError("Already drawn")
        artifact = selection()
        write_json(PIN, artifact)
        print(artifact["selected"])
    else:
        write_json(DRAW, new_draws())
