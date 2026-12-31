"""Declared public search, shared 600 scenes per candidate. Run from this folder."""

import csv
from functools import partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
import sys
from statistics import mean
from collections import Counter
from baseline import fixed
from plant import GROUPS, sample, trial

HERE = Path(__file__).resolve().parent


def scenes():
    for i, group in enumerate(GROUPS):
        for k in range(120):
            yield sample(group, (i * 120 + k + 1) << 16)


def digest(file):
    return sha256(Path(file).read_bytes()).hexdigest()


def run(name):
    if name == "once":
        policy = fixed
    elif name.startswith("p"):
        policy = partial(fixed, fraction=int(name[1:]) / 100)
    else:
        policy = import_module(name).control
    rows = [
        dict(group=s.group, seed=s.seed, target=s.target, **trial(s, policy))
        for s in scenes()
    ]
    path = HERE / "development"
    path.mkdir(exist_ok=True)
    with (path / f"{name}.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for group in (*GROUPS, "total"):
        cases = [r for r in rows if r["group"] == group or group == "total"]
        print(
            name,
            group,
            sum(r["ok"] for r in cases),
            sum(r["false_accept"] for r in cases),
            round(mean(abs(r["error"]) for r in cases) / 1000, 3),
            round(mean(r["time"] for r in cases), 2),
            Counter(r["outcome"] for r in cases if not r["ok"]),
        )
    files = [
        Path(__file__),
        HERE / "plant.py",
        HERE / "panel.py",
        HERE / ("baseline.py" if name.startswith(("p", "o")) else name + ".py"),
        path / f"{name}.csv",
    ]
    with (path / f"{name}.sha256").open("x") as f:
        for p in files:
            print(digest(p), p.relative_to(HERE), file=f)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        run(name)
