"""Optional pre-contact X check on the combined dry rig.

Compare a time-stamped, quantized axis reading to the fixture reference.
Passive replay scans every approach. Re-integrate trips with an actual
stationary hold. The emitting cell owns the stop diagnosis and interlocks.
"""

import argparse
from collections import Counter, deque
import gzip
import io
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256

import numpy as np

from experiments.pcr.v3.model import OFFSET, LIMIT
from experiments.pcr.v5 import study as s
from experiments.pcr.v5.model import Fit
from scripts.pcr05_joint import DEST as INPUT, main as verify_combined
from scripts.pcr05_recheck import ADVANCE_MM, EnduranceCell

DEST = s.HERE / "encoder"
TARGET_MM = ADVANCE_MM - OFFSET
WINDOW_MM = LIMIT["xy"]
RESOLUTION_MM = 0.02
LAG_STEPS = 1


def encoder_x(frame):
    # Frame 11 is the existing wrist X slide (m), not the position of the part.
    return round(float(frame[11]) * 1000 / RESOLUTION_MM) * RESOLUTION_MM


def aligned(x):
    return x is not None and abs(x - TARGET_MM) <= WINDOW_MM


class Approach:
    def __init__(self, path, samples):
        self.path = path
        self.samples = samples
        self.reading = None
        self.tripped = False

    def rows(self):
        previous = None
        previous_stage = None
        for stage, command in self.path.rows():
            if previous_stage == "engage" and stage == "touch":
                self.reading = (
                    self.samples[0] if len(self.samples) == LAG_STEPS + 1 else None
                )
                if not aligned(self.reading):
                    self.tripped = True
                    # No contact move is authorized. Keep the previous setpoint
                    # and use the unmodified cell's stationary contact check.
                    yield "held", previous
                    return
            yield stage, command
            previous, previous_stage = command, stage


class GuardedCell(EnduranceCell):
    def plan(self, op, fault):
        p = super().plan(op, fault)
        self.samples = deque(maxlen=LAG_STEPS + 1)
        if op not in ("open", "close"):
            return p
        self.guard = Approach(p, self.samples)
        return self.guard

    def frame(self, n, pickup):
        f = super().frame(n, pickup)
        self.samples.append(encoder_x(f))
        return f


def rerun(source):
    r = {k: v for k, v in source.items() if k not in ("steps", "operations", "checks")}
    # JSON has no tuple type. Restore the public fixture representation used
    # to seed the sensor noise, then check it against the archived coordinates.
    fixture = s.fixture(r["seed"], r["kind"], r["zone"])
    if s.c3.wire(fixture) != s.c3.wire(r["params"]):
        raise ValueError("fixture mismatch")
    c = GuardedCell(
        r["kind"],
        fixture,
        "back",
        r["loads"],
        r["fault"],
        Fit(**r["fit"]),
        r["delay_ms"],
    )
    tracks, ops, t = [], [], 0
    for i, op in enumerate(s.old.ORDER):
        frames = []
        for _ in c.run(op, frames=frames):
            pass
        f = np.asarray(frames, dtype="<f4")
        tracks.append(f)
        o = dict(index=i, t=t, vessel=r["kind"], station="fixture", **c.last)
        t += o["steps"]
        if op in ("open", "close"):
            o.update(axis_reading_mm=c.guard.reading, axis_trip=c.guard.tripped)
        ops.append(o)
        if o["reason"] != "ok" or o.get("axis_trip"):
            break
    r.update(steps=t, operations=ops)
    r["checks"] = s.check(r, tracks)
    s.prior.prior.before.labels(r, tracks)
    return r, tracks


def decision(o, f):
    boundary = next((i for i, p in o["phases"] if p == "touch"), None)
    if boundary is None:
        return None
    sample = boundary - LAG_STEPS
    value = encoder_x(f[sample]) if sample >= 0 else None
    return dict(step=boundary, read_step=sample, x_mm=value, stop=not aligned(value))


def run(check):
    verify_combined("verify", 1)
    with np.load(INPUT / "tracks.npz", allow_pickle=False) as f:
        bank = dict(f)
    log, stops, witnesses = [], [], {}
    for group, rows in (("jobs", s.rows(INPUT)), ("probes", s.read_probes(INPUT))):
        for r in rows:
            reject = False
            for o in r["operations"]:
                if o["op"] not in ("open", "close"):
                    continue
                act = decision(o, bank[o["track"]])
                if act is None:
                    continue
                log.append(
                    dict(
                        group=group,
                        seed=r["seed"],
                        id=r.get("scene", r.get("group")),
                        kind=o["kind"],
                        op=o["op"],
                        index=o["index"],
                        track=o["track"],
                        **act,
                    )
                )
                if act["stop"]:
                    reject = True
                    break
            if reject:
                if group == "jobs":
                    raise ValueError("stop in work order")
                stops.append(r)
            elif group == "probes" and r["operations"][-1]["op"] == "return":
                witnesses.setdefault(r["kind"], r)
    records, proof, stats = [], {}, []
    with ProcessPoolExecutor(max_workers=4) as pool:
        inputs = stops + list(witnesses.values())
        for original, (r, tracks) in zip(inputs, pool.map(rerun, inputs), strict=True):
            for o, f in zip(r["operations"], tracks, strict=True):
                old = bank[original["operations"][o["index"]]["track"]]
                n = len(f) - int(o.get("axis_trip", False))
                if not np.array_equal(f[:n], old[:n]):
                    raise ValueError("trajectory changed before guard")
                proof[o["track"]] = f
            last = r["operations"][-1]
            trip = next((o for o in r["operations"] if o.get("axis_trip")), None)
            stats.append(
                dict(
                    seed=r["seed"],
                    kind=r["kind"],
                    fault=r["fault"],
                    v5_combined=original["operations"][-1]["reason"],
                    old_checks="|".join(original["checks"]),
                    guard=bool(trip),
                    x_mm=trip["axis_reading_mm"] if trip else None,
                    op=last["op"],
                    result=last["reason"],
                    tool_N=last["tool_N"],
                    checks="|".join(r["checks"]),
                )
            )
            records.append(r)
    out = io.BytesIO()
    np.savez_compressed(out, **proof)
    data = {
        "approaches.csv": s.c3.csv_bytes(log),
        "stops.csv": s.c3.csv_bytes(stats),
        "tracks.npz": out.getvalue(),
        "trials.jsonl.gz": gzip.compress(
            b"".join(s.c3.wire(r) + b"\n" for r in records), mtime=0
        ),
    }
    files = {k: s.c3.artifact(DEST / k, v, check) for k, v in data.items()}
    report = dict(
        source=sha256((s.ROOT / "scripts/pcr05_encoder.py").read_bytes()).hexdigest(),
        combined=sha256((INPUT / "report.json").read_bytes()).hexdigest(),
        reference_mm=TARGET_MM,
        window_mm=WINDOW_MM,
        quantum_mm=RESOLUTION_MM,
        lag_ms=1000 * s.DT * LAG_STEPS,
        approaches=dict(Counter(r["group"] for r in log)),
        stops=len(stops),
        rerun=len(stats),
        files=files,
    )
    s.c3.artifact(DEST / "report.json", s.c3.document(report), check)
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    run(parser.parse_args().check)
