"""Replay archived actions in the original referee without re-running policies."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import groupby
import json
from pathlib import Path

from labbench.api import Action
from experiments.contact.v2.fixtures import Assembly, DockV2
from .analyze import read_scores, write
from .feedback import load
from .run import HERE, GROUP, SIZES, draw, key, trace_hash


def longest(flags):
    return max((len(list(seq)) for ok, seq in groupby(flags) if ok), default=0)


def replay(pair):
    row, moves = pair
    with DockV2(int(row["seed"]), row["group"]) as cell:
        clearance = []
        for count, *target in moves:
            action = Action(*target)
            for _ in range(count):
                cell.apply(action)
                clearance.append(cell.min_clearance)
        scored = cell.result()
        for k, v in scored.items():
            if row[k] != ("" if v is None else str(v)):
                raise ValueError(f"Result mismatch {key(row)} {k}")
        if trace_hash(cell) != row["trace_sha256"]:
            raise ValueError(f"Trace mismatch {key(row)}")
        last = [t for t in cell.trace if t[-2] == cell.tries]
        at_depth = [t for t in last if t[-5] >= 0.020]
        good = longest(t[-3] for t in last)
        return dict(
            version=row["version"],
            group=row["group"],
            seed=row["seed"],
            result=row["reason"],
            attempts=cell.tries,
            steps=cell.steps,
            last_depth_mm=round(max(t[-5] for t in last) * 1000, 5),
            deep_ticks=len(at_depth),
            longest_valid=good,
            deep_outside=sum(clearance[t[0] - 1] < 0 for t in at_depth),
            deep_offcenter=sum(t[-4] > 1 for t in at_depth),
            withdrew=int(cell.lowest >= 0.010 and not cell.in_contact),
        )


def audited_cases(path, all_cases):
    manifest = json.loads((path / "manifest.json").read_text())
    stage = manifest["split"]
    if stage == "dev":
        ids = draw(stage, 20261231)
    else:
        data = json.loads((HERE / "draws.json").read_text())["batches"][stage]
        ids = draw(stage, data["root"])
        if ids != data["ids"]:
            raise ValueError("Mismatch with draw")
    versions = list(manifest["programs"])
    if manifest["ids"] != ids or manifest["groups"] != list(GROUP):
        raise ValueError("Mismatch with manifest")
    if stage != "dev":
        freeze = json.loads((HERE / "freeze.json").read_text())
        selected = {v: freeze["programs"][v] for v in freeze["selected"].values()}
        if (
            manifest["programs"] != selected
            or manifest["files"] != freeze["files"]
            or manifest["environment"] != freeze["environment"]
        ):
            raise ValueError("Incorrect lock")
    scores = path / "scores.csv"
    read_scores(scores, versions, SIZES[stage])
    moves = load(path / "actions.json.gz")
    controls, cases = set(), []
    with scores.open() as fp:
        for row in csv.DictReader(fp):
            seed, group = int(row["seed"]), row["group"]
            if seed not in ids:
                raise ValueError("Unexpected start")
            for k, v in vars(Assembly.sample(seed, group)).items():
                if str(v) != row[k]:
                    raise ValueError(f"Assembly mismatch {key(row)} {k}")
            commands = moves.pop(key(row))
            if sum(x[0] for x in commands) != int(row["steps"]):
                raise ValueError("Incorrect step count")
            pair = row["version"], group
            if all_cases or row["success"] == "0" or pair not in controls:
                cases.append((row, commands))
            if row["success"] == "1":
                controls.add(pair)
    if moves:
        raise ValueError("Unused commands")
    return cases


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    cases = audited_cases(args.directory, args.all)
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(replay, cases, chunksize=3))
    write(args.output, rows)
    print(
        f"{len(rows)} matching scores and trace hashes, "
        f"{sum(r['result']!='ok' for r in rows)} failures replayed."
    )


if __name__ == "__main__":
    main()
