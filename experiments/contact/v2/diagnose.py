"""Read-only inspection of failed insertions. Geometry is for the judge only."""

import csv
import sys

from labbench.api import Action
from .audit import dataset
from .run import fixture, key


def inspect(row, moves):
    with fixture("dock", int(row["seed"]), row["group"]) as cell:
        window = []
        for n, *control in moves:
            a = Action(*control)
            for _ in range(n):
                cell.apply(a)
                depth, error, good = cell.trace[-1][15:18]
                if depth >= 0.020:
                    obs = cell.observe()
                    window.append(
                        (
                            cell.tries,
                            depth,
                            error,
                            cell.min_clearance,
                            max(map(abs, obs.forces_n[:2])),
                            cell.streak,
                            good,
                        )
                    )
        if cell.result()["reason"] != row["reason"]:
            raise RuntimeError(key(row))
        final = [r for r in window if r[0] == cell.tries]
        result = dict(
            group=row["group"],
            seed=row["seed"],
            reason=row["reason"],
            attempts=cell.tries,
            final_deep_samples=len(final),
        )
        if not final:
            return result
        deepest = max(final, key=lambda t: t[1])
        return dict(
            **result,
            max_streak=max(t[5] for t in final),
            negative_margin=sum(t[3] < 0 for t in final),
            depth_mm=round(1000 * deepest[1], 5),
            error_mm=round(deepest[2], 6),
            clearance_um=round(1e6 * deepest[3], 6),
            lateral_n=round(deepest[4], 6),
        )


def main():
    rows, moves = dataset("dock")
    fields = "group seed reason attempts final_deep_samples max_streak negative_margin depth_mm error_mm clearance_um lateral_n"
    writer = csv.DictWriter(sys.stdout, fieldnames=fields.split(), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        if row["version"] == "v2" and row["reason"] != "ok":
            writer.writerow(inspect(row, moves[key(row)]))


if __name__ == "__main__":
    main()
