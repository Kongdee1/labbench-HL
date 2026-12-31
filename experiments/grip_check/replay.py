"""Descriptive replay only. Compare two archived trials, without changing labels."""

import csv
import sys
from pathlib import Path

from run import Workcell, trial

ARCHIVE = Path(__file__).with_name("v1") / "trials.csv"


class Trace(Workcell):
    def restart(self):
        self.frames = []
        return super().restart()

    def step(self, action):
        sensors = super().step(action)
        x, y, z = self.oracle().objects["vial"].xyz_m
        contacts = {
            self._model.geom(g).name
            for c in self._data.contact
            for g in c.geom
            if self._model.geom("vial_shell").id in c.geom
        }
        self.frames.append((sensors, (x, y, z), contacts))
        return sensors


def main():
    with ARCHIVE.open() as f:
        expected = {
            int(r["offset_mm"]): r
            for r in csv.DictReader(f)
            if r["seed"] == "0" and r["axis"] == "y"
        }
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        [
            "offset_mm",
            "time_s",
            "rise_mm",
            "y_shift_mm",
            "gap_mm",
            "force_z_n",
            "both_pads",
            "table",
        ]
    )
    with Trace(rgb=False) as cell:
        cell.reset(seed=0)
        for offset in (12, 16):
            result = trial(cell, "y", offset)
            if any(str(v) != expected[offset][k] for k, v in result.items()):
                raise RuntimeError("Replay differs from archived trial")
            _, y0, z0 = cell.frames[19][1]
            for s, (_, y, z), touching in cell.frames[171:]:
                writer.writerow(
                    [
                        offset,
                        round(s.time_s, 2),
                        round((z - z0) * 1000, 3),
                        round((y - y0) * 1000, 3),
                        round(sum(s.joints_m[3:]) * 1000, 3),
                        round(s.forces_n[2], 5),
                        int({"left_pad", "right_pad"} <= touching),
                        int("table" in touching),
                    ]
                )


if __name__ == "__main__":
    main()
