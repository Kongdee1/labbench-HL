"""Supplementary open, frozen-model diagnostics for all signed assembly limits.

Keep these checks separate from the preregistered comparisons. The seed is
the published v5 challenge origin. The two alignment extremes shared with
the main suite are intentional replicates, not extra independent trials.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from hashlib import sha256
from itertools import product

import numpy as np
from experiments.pcr.v5 import study
from experiments.pcr.v5.model import Fit, SPEC, VARIANTS
from experiments.pcr.v5.strength import margins

DEST = study.HERE / "assembly-corners.csv"


def cases(seed):
    for signs in product([-1, 1], repeat=5):
        fit = Fit(
            **{
                k: x * s
                for (k, x), s in zip(SPEC["bounds_mm"].items(), signs, strict=True)
            }
        )
        for kind, variant, lag in product(study.SPEC["rack"], VARIANTS, (1, 2)):
            yield seed, kind, variant, lag, fit


def run(case):
    seed, k, v, delay, fit = case
    load = [13, 67]
    params = study.fixture(seed, k, "middle")
    c = study.Cell(k, params, v, load, "load", fit, delay)
    ops, tracks, t = [], [], 0
    digest = sha256()
    for i, name in enumerate(study.old.ORDER):
        frames = []
        for _ in c.run(name, frames=frames):
            pass
        f = np.asarray(frames, dtype="<f4")
        digest.update(f.tobytes())
        tracks.append(f)
        ops.append(dict(index=i, t=t, vessel=k, station="fixture", **c.last))
        t += c.last["steps"]
        if c.last["reason"] != "ok":
            break
    r = dict(
        seed=seed,
        kind=k,
        params=params,
        fault="load",
        loads=load,
        zone="middle",
        group="corners",
        fit=asdict(fit),
        delay_ms=delay,
        steps=t,
        operations=ops,
    )
    checks = study.check(r, tracks)
    peak = study.peak(r, "stress_MPa")
    times = [
        (o["trigger_tick"] - o["snap_tick"]) / 16
        for o in ops
        if o["trigger_tick"] is not None and o["snap_tick"] is not None
    ]
    return dict(
        variant=v,
        kind=k,
        seed=seed,
        open_N=load[0],
        close_N=load[1],
        delay_ms=delay,
        **{name + "_mm": x for name, x in asdict(fit).items()},
        operations=len(ops),
        reason=c.last["reason"],
        checks="|".join(checks),
        tool_N=study.peak(r, "tool_N"),
        keeper_N=study.peak(r, "keeper_N"),
        reaction_N=study.peak(r, "reaction_N"),
        deflection_mm=study.peak(r, "deflection_mm"),
        travel_mm=study.peak(r, "travel_mm"),
        trigger_ms=max(times, default=None),
        stress_MPa=peak,
        **margins(peak),
        tracks_sha256=digest.hexdigest(),
    )


def main(check, workers):
    frozen = study.c3.load(study.LOCK)
    start = study.c3.load(study.START)
    if (
        frozen["files"] != study.sources()
        or sha256(study.LOCK.read_bytes()).hexdigest() != start["freeze"]
    ):
        raise ValueError("not the frozen model")
    with ProcessPoolExecutor(max_workers=workers) as pool:
        data = []
        for row in pool.map(run, cases(start["seed"])):
            data.append(row)
            if row["checks"] or row["reason"] != "ok" or len(data) % 32 == 0:
                print(len(data), row, flush=True)
    study.c3.artifact(DEST, study.c3.csv_bytes(data), check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    options = parser.parse_args()
    main(options.check, options.workers)
