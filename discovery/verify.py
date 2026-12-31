"""Check a local discovery run against its independently retained report."""

import argparse
import gzip
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from benchmark.isolation import FrozenPolicy
from benchmark.runner import replay
from benchmark.t01 import MAX_STEPS, VERSION

from .run import ROUNDS, SEEDS, candidate, rank


def verify(folder: Path, report: Path):
    record = json.loads(report.read_text())
    versions = record["iterations"]
    round_id = record.get("round_id", 1)
    if (
        record["version"] != VERSION
        or record["track"] != "development/sensors"
        or round_id not in (1, 2)
        or len(versions) != ROUNDS
    ):
        raise ValueError("Wrong protocol or incomplete run")
    for index, row in enumerate(versions):
        root = folder / f"v{index}"
        policy = FrozenPolicy.load(root / "policy.py", row["sha256"])
        gap = row.get("gap_px")
        if (gap is None) != (round_id == 1):
            raise ValueError("Wrong policy family")
        if row["version"] != root.name or policy != candidate(row["plane_mm"], gap):
            raise ValueError("Unexpected policy")
        trials = row["trials"]
        if tuple(t["seed"] for t in trials) != SEEDS:
            raise ValueError("Incomplete or unexpected seed list")
        for trial in trials:
            trace = root / str(trial["seed"]) / "trace.json.gz"
            if hashlib.sha256(trace.read_bytes()).hexdigest() != trial["trace_sha256"]:
                raise ValueError(f"Trace hash mismatch at {trace}")
            with gzip.open(trace, "rt") as stream:
                data = json.load(stream)
            if data["seed"] != trial["seed"] or data["policy_sha256"] != policy.sha256:
                raise ValueError(f"Wrong source or seed at {trace}")
            if data["abort"] is None and (
                len(data["frames"]) != MAX_STEPS + 1
                or len(data["actions"]) != MAX_STEPS
            ):
                raise ValueError(f"Truncated run at {trace}")
            if json.loads(json.dumps(asdict(replay(trace)))) != trial["score"]:
                raise ValueError(f"Score mismatch at {trace}")
        if list(rank(trials)) != row["rank"]:
            raise ValueError("Rank mismatch")
    selected = max(versions, key=lambda v: v["rank"])["version"]
    if selected != record["selected"]:
        raise ValueError("Selection mismatch")
    return selected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    print("Verified selected policy", verify(args.folder, args.report))
