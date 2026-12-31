"""Frozen development grid with and without a spring. Run from repository root."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from hashlib import sha256
import csv
import platform
import json

from ..v6.run import AXES, CORNERS
from .model import Leaf, HERE, CFG, RATE
from .cycle import Cycle


def grid():
    return list(
        product(
            AXES + CORNERS, CFG["equivalent_release_N"], CFG["rest_deg"], CFG["tau_s"]
        )
    )


def jobs():
    for i, case in enumerate(grid()):
        for name, leaf in [("bare", None), ("leaf", Leaf())]:
            yield name, i, case, leaf, 27
    # Separate seating sensitivity sweep, same hinge and all offset corners.
    for i, (o, seat, rest) in enumerate(
        product(AXES + CORNERS, CFG["equivalent_close_N"], [75, 125])
    ):
        yield "seat", i, (o, 20, rest, 0.25), Leaf(), seat
    # Screen manufacturing variation, including weak capture and stiff release.
    for i, (bite, angle, scale, mu) in enumerate(
        product(
            [0.20, 0.45, 0.60, 0.75], [94.0, 96.0, 98.0], [0.5, 1.0, 1.5], [0.0, 0.15]
        )
    ):
        yield (
            "tolerance",
            i,
            ((0.5, 0.5, 0.5), 20, 75, 0.25),
            Leaf(angle, bite, scale * RATE, mu),
            27,
        )


def simulate(job):
    group, i, case, leaf, seat = job
    run = Cycle(case, leaf, CFG["seed"] + i)
    out = run.run(seat)
    return dict(
        group=group,
        index=i,
        offset=case[0],
        release_N=case[1],
        rest_deg=case[2],
        tau_s=case[3],
        center_deg=leaf.center_deg if leaf else None,
        bite_mm=leaf.bite if leaf else None,
        k_N_mm=leaf.rate if leaf else None,
        mu=leaf.friction if leaf else None,
        seat_N=seat,
        **out,
    )


def summary(rows):
    return dict(
        n=len(rows),
        opened=sum("open_deg" in r for r in rows),
        held=sum(bool(r.get("held")) for r in rows),
        seated=sum(bool(r.get("closed")) for r in rows),
        stop=dict(Counter(r["stop"] for r in rows)),
        min_away_deg=min(
            (r["min_away_deg"] for r in rows if "held" in r), default=None
        ),
        max_sweep_N=max((r.get("sweep_peak_N", 0) for r in rows), default=None),
    )


def main():
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(simulate, jobs(), chunksize=6))
    with (HERE / "cycles.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=list(dict.fromkeys(k for r in rows for k in r)),
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}
            )
    sources = [
        "model.py",
        "cycle.py",
        "run.py",
        "../v6/parameters.json",
        "../v6/contact.py",
        "../v6/control.py",
        "../v6/run.py",
        "../v5/blade.step",
        "cycles.csv",
    ]
    report = dict(
        python=platform.python_version(),
        seed=CFG["seed"],
        hashes={k: sha256((HERE / k).read_bytes()).hexdigest() for k in sources},
        results={
            g: summary([r for r in rows if r["group"] == g])
            for g in ("bare", "leaf", "seat", "tolerance")
        },
    )
    print(report["results"])
    (HERE / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
