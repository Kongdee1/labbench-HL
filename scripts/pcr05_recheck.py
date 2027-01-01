"""Supplementary endurance and fit tests, independent of the v5 frozen score.

Use the same drivable axes. Change only the in-plane insertion distance on
the endurance stand. For the separate placement study, sort thin guides by
their measured half-width within the existing tolerance. No state resets.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from hashlib import sha256
import gzip
import io
from itertools import product

import numpy as np
from experiments.pcr.v3.motion import Path
from experiments.pcr.v5 import study
from experiments.pcr.v5.model import HERE, Fit, VARIANTS, radius
from experiments.pcr.v5.motion import flip
from experiments.pcr.v5.strength import margins
from scripts.pcr05_review import check_section

DEST = HERE / "supplement"
ADVANCE_MM = 1.5
LOWER_MM = 0.010


class EndurancePath(Path):
    def move(self, name, xyz=None, *args, **kwargs):
        if name in ("engage", "touch", "pry", "press", "unload"):
            xyz = np.array(xyz, dtype=float)
            xyz[0] += ADVANCE_MM
        # Recompute stroke duration using the existing speed limit.
        super().move(name, xyz, *args, **kwargs)


class EnduranceCell(study.Cell):
    def plan(self, op, fault):
        if op not in ("open", "close"):
            return super().plan(op, fault)
        p = EndurancePath(self.d.ctrl * 1000)
        flip(p, self.kind, op == "open", fault, radius(self.variant))
        return p


def simulate(case):
    mode, seed, k, v, delay, fit, sign = case
    params = study.fixture(seed, k, "middle")
    if sign:
        # Explicit fixture challenge at the public bounds, combined in the
        # direction opposite to the rail. Do not pass measurements to policy.
        params["xy"] = (params["xy"][0], sign * 0.018)
        params["offset"] = (params["offset"][0], sign * 0.035)
    extended = mode in ("original", "advance")
    cls = EnduranceCell if mode in ("advance",) else study.Cell
    sequence = (
        (["place"] + 24 * ["open", "close"] + ["return"])
        if extended
        else study.old.ORDER
    )
    load = [13, 67]
    c = cls(k, params, v, load, "load", fit, delay)
    ops, tracks, t = [], [], 0
    digest = sha256()
    for i, name in enumerate(sequence):
        frames = []
        for _ in c.run(name, frames=frames):
            pass
        f = np.asarray(frames, dtype="<f4")
        digest.update(f.tobytes())
        if tracks and (
            not np.array_equal(tracks[-1][-1, 1:16], f[0, 1:16])
            or not np.array_equal(tracks[-1][-1, 25:27], f[0, 25:27])
        ):
            raise ValueError("discontinuity")
        tracks.append(f)
        o = dict(index=i, t=t, vessel=k, station="fixture", **c.last)
        check_section(o, v, fit)
        if extended:
            errors = study.old.trace(o, f[:, :25])
            if errors:
                raise ValueError(errors)
        ops.append(o)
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
        group=mode,
        fit=asdict(fit),
        fit_name=mode,
        delay_ms=delay,
        steps=t,
        operations=ops,
    )
    checks = [] if extended else study.check(r, tracks)
    study.prior.prior.before.labels(r, tracks)
    r["checks"] = checks
    peak = study.peak(r, "stress_MPa")
    times = [
        (o["trigger_tick"] - o["snap_tick"]) / 16
        for o in ops
        if o["trigger_tick"] is not None and o["snap_tick"] is not None
    ]
    summary = dict(
        mode=mode,
        variant=v,
        kind=k,
        seed=seed,
        open_N=load[0],
        close_N=load[1],
        delay_ms=delay,
        **{name + "_mm": x for name, x in asdict(fit).items()},
        xy_y_mm=params["xy"][1],
        offset_y_mm=params["offset"][1],
        operations=len(ops),
        cycles=c.visits,
        reason=c.last["reason"],
        pair=c.last["unexpected"],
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
    return summary, r, tracks


def cases(seed):
    for v, k in product(VARIANTS, study.SPEC["rack"]):
        for name in ["advance", "original"]:
            yield name, seed, k, v, 1, Fit(), 0
    # Same actual insertion pose as the original corner failure, with a matched guide.
    for mode, d in [("bind", -0.015), ("matched", LOWER_MM)]:
        for v in VARIANTS:
            yield mode, seed, "pcr200", v, 1, Fit(-0.015, -0.010, 0.010, d, -0.010), 0
    # Other end of the selected interval (+0.015 mm) was tested in the full grid.
    for signs in product([-1, 1], repeat=4):
        a, b, c, d = signs
        fit = Fit(a * 0.015, b * 0.010, c * 0.010, LOWER_MM, d * 0.010)
        for v, lag in product(VARIANTS, (1, 2)):
            yield "sorted", seed, "pcr200", v, lag, fit, 0
    for v, sign, r, h, w in product(
        VARIANTS, (-1, 1), (-0.015, 0.015), (-0.010, 0.010), (LOWER_MM, 0.015)
    ):
        yield "edge", seed, "pcr200", v, 2, Fit(r, h, 0.010, w, -sign * 0.010), sign


def job(case):
    summary, r, tracks = simulate(case)
    if case[0] in ("sorted", "edge"):
        return summary, None, []
    return summary, r, tracks


def main(check, workers):
    start = study.c3.load(study.START)
    if study.c3.load(study.LOCK)["files"] != study.sources():
        raise ValueError("model changed")
    rows, records, bank, cycles = [], [], {}, []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for z, r, tracks in pool.map(job, cases(start["seed"])):
            rows.append(z)
            if r:
                r["variant"] = z["variant"]
                records.append(r)
                for o, f in zip(r["operations"], tracks, strict=True):
                    bank[o["track"]] = f
                    cycles.append(
                        dict(
                            mode=z["mode"],
                            variant=z["variant"],
                            kind=z["kind"],
                            index=o["index"],
                            op=o["op"],
                            reason=o["reason"],
                            pair=o["unexpected"],
                            end_x_mm=float(f[-1, 2]) * 1000,
                            peak_x_mm=float(f[:, 2].max()) * 1000,
                            weak_N=o["weak_N"],
                            tool_N=o["tool_N"],
                            stress_MPa=o["stress_MPa"],
                            strength_ok=o["strength_ok"],
                            fatigue_ok=o["fatigue_ok"],
                            track=o["track"],
                        )
                    )
            if r or z["reason"] != "ok" or len(rows) % 16 == 0:
                print(
                    len(rows),
                    z["mode"],
                    z["variant"],
                    z["kind"],
                    z["cycles"],
                    z["reason"],
                    z["pair"],
                    z["checks"],
                    z["stress_MPa"],
                    flush=True,
                )
    buf = io.BytesIO()
    np.savez_compressed(buf, **bank)
    artifacts = {
        "cases.csv": study.c3.csv_bytes(rows),
        "cycles.csv": study.c3.csv_bytes(cycles),
        "trials.jsonl.gz": gzip.compress(
            b"".join(study.c3.wire(r) + b"\n" for r in records), mtime=0
        ),
        "tracks.npz": buf.getvalue(),
    }
    files = {
        file: study.c3.artifact(DEST / file, raw, check)
        for file, raw in artifacts.items()
    }
    meta = dict(
        freeze=start["freeze"],
        seed=start["seed"],
        code=sha256(
            study.ROOT.joinpath("scripts/pcr05_recheck.py").read_bytes()
        ).hexdigest(),
        advance_mm=ADVANCE_MM,
        guide_min_mm=LOWER_MM,
        files=files,
    )
    study.c3.artifact(DEST / "report.json", study.c3.document(meta), check)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    main(args.check, args.workers)
