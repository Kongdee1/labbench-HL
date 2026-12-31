"""Last 18 development trials: six misses plus four controls per affected group."""

import csv
from pathlib import Path
from unittest.mock import patch

from . import run


def selection(task, stage, n):
    assert (task, stage, n) == ("dock", "dev", 18)
    with (run.HERE / "dock/expanded/scores.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    cases = []
    for group in ("combined", "square", "stress"):
        pool = [r for r in rows if r["group"] == group]
        probes = [r for r in pool if not int(r["success"])]
        controls = [r for r in pool if int(r["success"])][:4]
        cases.extend((int(r["seed"]), group) for r in probes + controls)
    assert len(cases) == n
    return 218, cases


if __name__ == "__main__":
    with patch.object(run, "scenes", selection):
        run.execute("dock", "dev", Path("results/d2-refine"), 18, 3, True)
