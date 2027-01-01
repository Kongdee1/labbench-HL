"""Compare wire bytes, not the tuple/list distinction lost when reading JSON."""

import csv
import sys
from experiments.pcr.v2.substeps.study import first, main, OLD, OUT, c3

DEST = OUT / "wire.csv"


def compare():
    meta = c3.load(OLD / "report.json")
    with (OUT / "comparison.csv").open() as f:
        evidence = list(csv.DictReader(f))
    results = []
    for baseline, run in zip(first.rows(OLD), evidence, strict=True):
        seed, scene = baseline["seed"], baseline["scene"]
        if (int(run["seed"]), run["scene"]) != (seed, scene):
            raise ValueError("row")
        path = OUT / f"difference-{seed}-{scene}.json"
        if run["unchanged"] == "False":
            repeated = c3.load(path)
            if c3.sha(c3.wire(repeated)) != run["record_sha"]:
                raise ValueError("raw record")
        same = c3.sha(c3.wire(baseline)) == run["record_sha"]
        room = meta["files"][scene + ".npz"] if seed == meta["paired_seeds"][0] else ""
        results.append(
            dict(
                seed=seed,
                scene=scene,
                record_equal=same,
                room_equal=room == run["room_sha"] if room else "n/a",
                operations=len(baseline["operations"]),
                sha256=run["record_sha"],
            )
        )
    return results


def verify(create=False):
    data = main("verify")
    evidence = compare()
    c3.artifact(DEST, c3.csv_bytes(evidence), not create)
    data["wire_equal"] = sum(r["record_equal"] for r in evidence)
    data["room_equal"] = sum(r["room_equal"] is True for r in evidence)
    return data


if __name__ == "__main__":
    print(verify(sys.argv[1:] == ["--create"]))
