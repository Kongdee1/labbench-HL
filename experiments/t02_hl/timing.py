"""Development feedback on speed and attempts, grouped without scene IDs."""

import csv
import json
from pathlib import Path
from statistics import mean
import sys

if __name__ == "__main__":
    path = Path(__file__).parent / "dev" / sys.argv[1]
    assert json.loads((path / "manifest.json").read_text())["split"] == "dev"
    with (path / "scores.csv").open() as f:
        rows = list(csv.DictReader(f))
    for group in dict.fromkeys(r["group"] for r in rows):
        trials = [r for r in rows if r["group"] == group]
        times = [float(r["seconds"]) for r in trials]
        tries = [int(r["attempts"]) for r in trials]
        print(
            group,
            "seconds mean/max",
            round(mean(times), 3),
            max(times),
            "attempts mean/max",
            round(mean(tries), 2),
            max(tries),
        )
