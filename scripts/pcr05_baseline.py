"""Re-measure both v4 dry load series with the v5 passive section gauge.

Require bitwise equality with all archived v4 single-precision pose and contact
tracks. The v5 material is used for a conditional strength comparison only.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from experiments.pcr.v4.cell import Cell
from experiments.pcr.v4 import study as old
from experiments.pcr.v5.model import HERE, Fit, VARIANTS, HEAD, radius
from experiments.pcr.v5.strength import Gauge, margins


class Instrumented(Cell):
    gauge = None

    def observe(self):
        bad = super().observe()
        if self.gauge is not None and (self.load[8] or bad):
            self.gauge.step(self.m, self.d, round(self.d.time * 16000))
        return bad


def replay(args):
    variant, r = args
    c = Instrumented(r["kind"], r["params"], variant, r["loads"], r["fault"])
    fit = Fit(radius=HEAD["nose_radius"] - radius(variant))
    c.gauge = Gauge(c.m, variant, fit)
    for o in r["operations"]:
        frames = []
        for _ in c.run(o["op"], frames=frames):
            pass
        if (
            old.c3.sha(np.asarray(frames, dtype=np.float32).tobytes()) != o["track"]
            or c.last["reason"] != o["reason"]
        ):
            raise ValueError((variant, r["seed"], r["kind"], r["loads"], o["op"]))
    peak = c.gauge.result()["stress_MPa"]
    return dict(
        variant=variant,
        seed=r["seed"],
        kind=r["kind"],
        open_N=r["loads"][0],
        close_N=r["loads"][1],
        matched_tracks=len(r["operations"]),
        stress_MPa=peak,
        **margins(peak),
    )


def rows():
    return [
        (v, r)
        for v in VARIANTS
        for r in old.read_probes(old.HERE / "validation" / v)
        if r["group"] == "paired"
        and r["zone"] == "middle"
        and r["fault"] in ("normal", "load")
    ]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    with ProcessPoolExecutor(max_workers=4) as pool:
        data = list(pool.map(replay, rows()))
    old.c3.artifact(HERE / "v4-witness.csv", old.c3.csv_bytes(data), args.check)
    print(len(data), sum(r["matched_tracks"] for r in data))
