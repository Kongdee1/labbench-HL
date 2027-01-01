"""Second, separately hashed dry run of both changes. Never replaces frozen v5."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
import gzip
from itertools import product
import io
from pathlib import Path
import secrets

import numpy as np

from experiments.pcr.v5 import study as s
from experiments.pcr.v5.model import Fit, SPEC, HERE, fit_for
from experiments.pcr.v5.trial import RackTrial, position, require, Trial
from scripts.pcr05_recheck import EnduranceCell, LOWER_MM, simulate
from scripts.pcr05_review import check_section

DEST = HERE / "combined"
BASE = HERE / "validation/back"


def select(k, fit):
    if k != "pcr200":
        return fit
    half = SPEC["bounds_mm"]["channel"]
    # Linear transform of the same normalized assembly error into the selected bin.
    f = (fit.channel / half + 1) * 0.5
    return replace(fit, channel=round(LOWER_MM + f * (half - LOWER_MM), 7))


class JointTrial(RackTrial):
    def issue(self, kind, name, role, site):
        require(name not in self.cells, "duplicate")
        self.cells[name] = EnduranceCell(
            kind, position(self.seed, kind, name), "back", fit=select(kind, Fit())
        )
        yield from self.operate(site, name, "place")
        if kind == "ep15":
            yield from self.operate(site, name, "open")
        yield from Trial.issue(self, kind, name, role, site)


def order(args):
    seed, scene, _ = args
    trial = JointTrial(seed, scene, "back")
    r = trial.play()
    r["checks"] = s.check(r, trial.tracks, trial.pixels)
    s.prior.prior.before.labels(r, trial.tracks)
    for o in r["operations"]:
        check_section(o, "back", select(o["kind"], Fit()))
    return r, trial.tracks


def probe(args):
    seed, k, zone, fault, loads, group, label, lag = args
    fit = select(k, fit_for(label, seed))
    cell = EnduranceCell(k, s.fixture(seed, k, zone), "back", loads, fault, fit, lag)
    ops, tracks, t = [], [], 0
    for i, op in enumerate(s.old.ORDER):
        frames = []
        for _ in cell.run(op, frames=frames):
            pass
        o = dict(index=i, t=t, vessel=k, station="fixture", **cell.last)
        check_section(o, "back", fit)
        tracks.append(np.asarray(frames, dtype=np.float32))
        ops.append(o)
        t += o["steps"]
        if o["reason"] != "ok":
            break
    r = dict(
        seed=seed,
        kind=k,
        params=cell.params,
        fault=fault,
        loads=loads,
        zone=zone,
        group=group,
        fit=asdict(fit),
        fit_name=label,
        delay_ms=lag,
        steps=t,
        operations=ops,
    )
    r["checks"] = s.check(r, tracks)
    s.prior.prior.before.labels(r, tracks)
    return r, tracks


def inputs():
    if s.sources() != s.c3.load(s.LOCK)["files"]:
        raise ValueError("v5 changed")
    return {
        name: s.c3.sha((Path(__file__).parent / name).read_bytes())
        for name in ["pcr05_joint.py", "pcr05_recheck.py", "pcr05_review.py"]
    }


def main(mode, workers):
    spec = inputs()
    start = s.c3.load(s.START)
    stamp = DEST / "start.json"
    if mode == "start":
        s.c3.artifact(
            stamp,
            s.c3.document(
                dict(
                    source=s.c3.git("rev-parse", "HEAD"),
                    files=spec,
                    freeze=start["freeze"],
                    seed=9200000000 + secrets.randbelow(100000000),
                )
            ),
            False,
        )
    lock = s.c3.load(stamp)
    if spec != lock["files"] or start["freeze"] != lock["freeze"]:
        raise ValueError("changed supplement")
    if mode == "verify":
        report = s.c3.load(DEST / "report.json")
        if lock != report["start"]:
            raise ValueError("stamp")
        for path, h in report["files"].items():
            if s.c3.sha((DEST / path).read_bytes()) != h:
                raise ValueError(path)
        return
    ref, original, jobs, tests, _ = s.matrix("validation", start["seed"], "back")
    fresh = [
        (lock["seed"] + n, k, "middle", "load", pair, "independent", "mixed", 1)
        for k, pair, n in product(s.SPEC["rack"], s.SPEC["loads"]["pairs"], range(3))
    ]
    bank, items, probes, other, repeat = {}, [], [], [], []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for fn, cases, target in (
            (order, jobs, items),
            (probe, tests, probes),
            (probe, fresh, other),
        ):
            for r, frames in pool.map(fn, cases):
                for o, f in zip(r["operations"], frames, strict=True):
                    bank.setdefault(o["track"], f)
                target.append(r)
                print(
                    r["seed"], r.get("scene", r.get("fault")), r["checks"], flush=True
                )
        for z, r, tracks in pool.map(
            simulate,
            [
                ("advance", lock["seed"], k, "back", 1, select(k, Fit()), 0)
                for k in s.SPEC["rack"]
            ],
        ):
            for o, f in zip(r["operations"], tracks, strict=True):
                bank.setdefault(o["track"], f)
                repeat.append(
                    dict(
                        kind=r["kind"],
                        index=o["index"],
                        op=o["op"],
                        reason=o["reason"],
                        pair=o["unexpected"],
                        tool_N=o["tool_N"],
                        stress_MPa=o["stress_MPa"],
                        strength_ok=o["strength_ok"],
                        fatigue_ok=o["fatigue_ok"],
                        track=o["track"],
                    )
                )
    # Rigid fixture checks use neither changed trajectory nor the thin guide.
    # Reference the unchanged v5 witnesses; do not count them as new runs.
    tools, pulls, static = [
        s.c3.load(BASE / (name + ".json")) for name in ("utility", "pull", "compliance")
    ]
    summary, tables = s.totals(
        ref, original, items, probes, tools, pulls, static, repeat
    )
    for key in ("utility", "witness_errors"):
        summary.pop(key)
    independent = [
        dict(
            seed=r["seed"],
            kind=r["kind"],
            open_N=r["loads"][0],
            close_N=r["loads"][1],
            reason=r["operations"][-1]["reason"],
            checks="|".join(r["checks"]),
            stress_MPa=s.peak(r, "stress_MPa"),
            **s.margins(s.peak(r, "stress_MPa")),
        )
        for r in other
    ]
    summary["new_trials"] = len(other)
    summary["new_joint"] = sum(
        r["reason"] == "ok" and not r["checks"] and r["strength_ok"] and r["fatigue_ok"]
        for r in independent
    )
    buf = io.BytesIO()
    np.savez_compressed(buf, **bank)
    outputs = {
        name: tables[name]
        for name in ["comparison.csv", "actions.csv", "probes.csv", "repeat.csv"]
    }
    outputs.update(
        {"independent.csv": s.c3.csv_bytes(independent), "tracks.npz": buf.getvalue()}
    )
    for name, rows in (("trials", items), ("probes", probes + other)):
        outputs[name + ".jsonl.gz"] = gzip.compress(
            b"".join(s.c3.wire(r) + b"\n" for r in rows), mtime=0
        )
    files = {k: s.c3.artifact(DEST / k, v, mode == "audit") for k, v in outputs.items()}
    s.c3.artifact(
        DEST / "report.json",
        s.c3.document(dict(start=lock, summary=summary, files=files)),
        mode == "audit",
    )
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["start", "verify", "audit"])
    parser.add_argument("--workers", type=int, default=7)
    args = parser.parse_args()
    main(args.mode, args.workers)
