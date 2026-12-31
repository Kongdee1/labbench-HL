"""Additional dev feedback on request: measured free and loaded windows."""

import sys
from itertools import groupby
from statistics import mean, pstdev
from .feedback import load
from .run import HERE


def windows(v):
    path = HERE / "dev" / v
    moves = load(path / "actions.json.gz")
    for key, data in load(path / "failure_sensors.json.gz").items():
        print(key.split("/")[1], "means±std: measured X,Y (mm), Fx,Fy (N)")
        series = [item[1:4] for item in moves[key] for _ in range(item[0])]

        def describe(label, rows):
            print(
                label,
                *[
                    f"{mean(c):.5f}±{pstdev(c):.5f}"
                    for c in zip(
                        *[(x * 1000, y * 1000, fx, fy) for x, y, z, fx, fy, fz in rows]
                    )
                ],
            )

        describe("first31", data[:31])
        for probe, seq in groupby(
            zip(series, data), key=lambda pair: pair[0][2] < 0.034
        ):
            part = list(seq)
            if probe:
                cmd = min((i[0] for i in part), key=lambda a: a[2])
                rows = [s for a, s in part if a == cmd][-22:]
                describe(f"{[round(1000*x,4) for x in cmd]} mm, n={len(rows)}", rows)


if __name__ == "__main__":
    windows(sys.argv[1])
