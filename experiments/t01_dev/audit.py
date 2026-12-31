"""Read-only post-search diagnostics for the fixed T01 motor schedule."""

import argparse
import csv
import gzip
import json
import sys
from pathlib import Path

from discovery.verify import verify

IMAGE_TICK = 15
TRANSFER_OFFSET = 220
MOVEMENT_TICKS = 430


def block_error_mm(trace):
    """Identify block attempts by their destination, including a skipped vial."""
    actions = trace["actions"]
    for start in (IMAGE_TICK, IMAGE_TICK + MOVEMENT_TICKS):
        transfer = start + TRANSFER_OFFSET
        if transfer >= len(actions):
            continue
        destination = actions[transfer]
        if isinstance(destination, dict) and (destination["x"], destination["y"]) == (
            0.17,
            0.075,
        ):
            pose = trace["frames"][IMAGE_TICK]["objects"]["block"]["pose"]["xyz_m"]
            return tuple(
                round(1000 * (actions[start][k] - v), 2) for k, v in zip("xy", pose)
            )
    # A skipped pickup must not become a measured zero error.
    return None, None


def audit(folder: Path, report: Path, output):
    verify(folder, report)
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        (
            "version",
            "public_seed",
            "block_dx_mm",
            "block_dy_mm",
            "block_bilateral_frames",
            "trace_sha256",
        )
    )
    record = json.loads(report.read_text())
    comparison = [record["comparison"]] if "comparison" in record else []
    for version in comparison + record["iterations"]:
        for trial in version["trials"]:
            path = folder / version["version"] / str(trial["seed"]) / "trace.json.gz"
            with gzip.open(path, "rt") as stream:
                trace = json.load(stream)
            bilateral = sum(
                {"left_pad", "right_pad"} <= set(f["objects"]["block"]["contacts"])
                for f in trace["frames"]
            )
            writer.writerow(
                (
                    version["version"],
                    trial["seed"],
                    *block_error_mm(trace),
                    bilateral,
                    trial["trace_sha256"],
                )
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    audit(args.folder, args.report, sys.stdout)
