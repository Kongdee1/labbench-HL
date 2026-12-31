"""Rebuild paired development transitions and post-freeze tables from score files."""

import argparse
import csv
import json

from . import analyze
from .run import HERE, DEV, GROUP, SIZES, program, source


def development(out):
    rows, changed, prior = [], [], {}
    for name in DEV:
        path = HERE / "dev" / name
        with (path / "scores.csv").open() as stream:
            data = list(csv.DictReader(stream))
        info = json.loads((path / "manifest.json").read_text())
        scores = {(r["group"], r["seed"]): int(r["success"]) for r in data}
        passed = sum(scores.values())
        prev = (
            "h" + str(int(name[1]) - 1)
            if name.startswith("h") and name != "h0"
            else "h0"
        )
        prior[name] = scores
        earlier = prior[prev]
        if scores.keys() != earlier.keys():
            raise ValueError("Unpaired development")
        changes = []
        for key, v in scores.items():
            if earlier[key] != v:
                changes.append(
                    dict(
                        before=prev,
                        after=name,
                        group=key[0],
                        seed=key[1],
                        old=earlier[key],
                        new=v,
                    )
                )
        changed.extend(changes)
        rows.append(
            dict(
                version=name,
                relative_to=prev,
                commit=info["commit"],
                **program(source(name)),
                n=len(scores),
                success=passed,
                wins=sum(t["new"] for t in changes),
                losses=sum(t["old"] for t in changes),
                delta_pp=round(100 * (passed - sum(earlier.values())) / len(scores), 4),
                mean_s=round(sum(int(r["steps"]) for r in data) * 0.02 / len(data), 4),
                wall_s=json.loads((path / "summary.json").read_text())["wall_s"],
                violations=sum(r["reason"] not in ("ok", "incomplete") for r in data),
                **{g: sum(x for (k, _), x in scores.items() if k == g) for g in GROUP},
            )
        )
    out.mkdir(exist_ok=False)
    analyze.write(out / "rounds.csv", rows)
    analyze.write(out / "transitions.csv", changed)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("stage", choices=SIZES)
    args = cli.parse_args()
    stage = args.stage
    path = HERE / stage
    if stage == "dev":
        development(path / "analysis")
    else:
        a = json.loads((HERE / "freeze.json").read_text())["selected"]
        analyze.main(
            [
                str(path / "scores.csv"),
                str(path / "analysis"),
                "--n",
                str(SIZES[stage]),
                "--a",
                a["A"],
                "--b",
                a["B"],
                "--c",
                a["C"],
            ]
        )


if __name__ == "__main__":
    main()
