"""Read synchronized bench traces offline. Never adjust the frozen controller or drive hardware."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path
import json
import math
from statistics import mean
from experiments.pcr.v6.study import c3, root
from experiments.pcr.v6.bench import crossing, measure
from experiments.pcr.v6.model import AXES, DRIVE

FIELDS = ("axis", "frequency_hz", "time_s", "command_mm", "position_mm", "limited")


def compare(path, v):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream, strict=True)
        if tuple(reader.fieldnames or []) != FIELDS:
            raise ValueError("expected " + ",".join(FIELDS))
        buckets = defaultdict(list)
        for row in reader:
            if (
                row["axis"] not in AXES + ["press"]
                or row["limited"] not in ("0", "1")
                or float(row["frequency_hz"]) not in DRIVE["sine_hz"]
            ):
                raise ValueError("unknown axis, limiter or excitation frequency")
            buckets[row["axis"], float(row["frequency_hz"])].append(row)
    if not buckets:
        raise ValueError("no observations")
    targets = c3.load(root("independent", v) / "witness/results.json")["frequency"]
    results = {}
    for axis in sorted({a for a, _ in buckets}):
        measured = []
        for hz in DRIVE["sine_hz"]:
            rows = buckets.get((axis, hz))
            if not rows:
                raise ValueError(f"{axis} lacks {hz} Hz")
            t, cmd, x = ([float(r[k]) for r in rows] for k in FIELDS[2:5])
            record = measure(t, cmd, x, hz)
            if max(cmd) - min(cmd) < 1e-4:
                raise ValueError("flat demand")
            measured.append(
                dict(
                    frequency_hz=hz,
                    **record,
                    limited=any(r["limited"] == "1" for r in rows),
                )
            )

        def error(row, sim):
            angle = math.radians(row["phase_deg"] - sim["phase_deg"])
            return (row["gain"] * math.cos(angle) - sim["gain"]) ** 2 + (
                row["gain"] * math.sin(angle)
            ) ** 2

        limited = any(r["limited"] for r in measured)
        fits = []
        if not limited:
            for pole in DRIVE["sweep_hz"]:
                sims = [
                    r for r in targets if r["pole_hz"] == pole and r["axis"] == axis
                ]
                if [a["frequency_hz"] for a in sims] != DRIVE["sine_hz"] or any(
                    r["saturated"] for r in sims
                ):
                    continue
                fits.append(
                    dict(
                        pole_hz=pole,
                        rms_complex_gain=math.sqrt(
                            mean(
                                error(a, b) for a, b in zip(measured, sims, strict=True)
                            )
                        ),
                    )
                )
        results[axis] = dict(
            limited=limited,
            bandwidth_hz=None
            if limited
            else crossing(DRIVE["sine_hz"], [x["gain"] for x in measured]),
            trials=measured,
            model_residuals=sorted(fits, key=lambda x: x["rms_complex_gain"]),
        )
    return dict(
        variant=v,
        source_sha256=c3.sha(path.read_bytes()),
        axes=results,
        missing=sorted(set(AXES + ["press"]) - set(results)),
        diagnostic_only=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--variant", choices=("back", "round"), default="back")
    args = parser.parse_args()
    print(json.dumps(compare(args.csv, args.variant), allow_nan=False, indent=2))
