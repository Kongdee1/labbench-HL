"""Simulation variant only. The frozen v1 apparatus and official benchmark remain untouched."""

from contextlib import contextmanager
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from unittest.mock import patch
import gzip
import json
import sys
import numpy as np
from labbench import sim
from experiments.contact.v3 import model, motion
from experiments.dry_handoff.v1 import physics, trial
from ..v1 import bench as b, validate, review
from ..v1.score import dangerous

HERE = b.HERE.parent / "diy"
CONFIG = b.CONFIG.with_name("diy-v1.json")
SPEC = json.loads(CONFIG.read_text())
FREE = np.array(SPEC["free_mm_s"])
LOAD = np.array(SPEC["loaded_mm_s"])
SEAT = SPEC["seat_mm_s"]
VERSIONS = ["receipt", "fast", "markers"]
PIN = b.dock.HERE / "dock.py"
ORIGINAL = b.development
RAMP = physics.ramp
TRAJECTORY = motion.trajectory


def envelope():
    if (
        SPEC["simulation_only"] is not True
        or not 0 < SEAT <= LOAD[2]
        or not np.all((LOAD > 0) & (LOAD <= FREE))
    ):
        raise ValueError("invalid speed profile")
    out = {}
    for i, axis in enumerate(SPEC["axes"]):
        speed = float(FREE[i])
        rpm = speed * 60 / axis["lead_mm"]
        margin = (axis["stroke_mm"] - SPEC["usable_mm"][i]) / 2
        stop = (
            speed * SPEC["latency_ms"] / 1000
            + speed**2 / (2 * SPEC["design_decel_mm_s2"][i])
            + SPEC["reserve_mm"]
        )
        if not (
            0 < SPEC["usable_mm"][i]
            and 0 < speed <= axis["catalog_mm_s"]
            and rpm <= SPEC["motor_rpm"]
            and 0 < stop <= margin
        ):
            raise ValueError("travel, stop reserve or rpm")
        out[axis["id"]] = dict(margin_mm=margin, needed_mm=round(stop, 3), rpm=rpm)
    return out


def inhibit(left, right, *, referenced, guarded, brake_ready):
    # Illustrative software comparison only. Independent hardware protection required.
    return not (
        all(v is True for v in (referenced, guarded, brake_ready))
        and np.isfinite([left, right]).all()
        and abs(left - right) <= SPEC["max_skew_mm"]
        and max(abs(left), abs(right)) <= SPEC["usable_mm"][1] / 2
    )


def box_ramp(begin, end, dwell):
    # A narrow commanded gap means the tool could be carrying a box.
    limits = (LOAD if min(begin[3], end[3]) < 0.04 else FREE).copy()
    if end[2] < begin[2] and end[2] < 0.02:
        limits[2] = SEAT
    with patch.object(physics, "SPEED", np.r_[limits / 1000, 0.05]):
        return RAMP(begin, end, dwell)


def profile(name, dt):
    # Split the final descent. Use the original bounded trapezoids on individual segments.
    actions = motion.plan(name)
    sequence = []
    for phase, a, hold in actions:
        speed = LOAD.copy()
        if phase == "seat":
            sequence.append(("lower", replace(a, z=a.z + 0.012), 0, speed.copy()))
        if phase in ("approach", "seat"):
            speed[2] = SEAT
        sequence.append((phase, a, hold, speed))
    previous = None
    for phase, a, hold, speed in sequence:
        segment = [] if previous is None else [("previous", previous, 0)]
        segment.append((phase, a, hold))
        with (
            patch.object(motion, "plan", lambda _: segment),
            patch.dict(model.D, speed=[*speed, 25, 25]),
        ):
            yield from TRAJECTORY(name, dt)
        previous = a


@contextmanager
def custom():
    envelope()
    # Bench-v1 provides the gripper geometry and local fixture ranges only.
    with (
        ORIGINAL(),
        patch.object(sim, "SPEED", np.r_[FREE / 1000, 0.025, 0.025]),
        patch.object(trial, "ramp", box_ramp),
        patch.dict(model.D, speed=[*LOAD, 25, 25]),
        patch.object(motion, "trajectory", profile),
    ):
        yield


def pin(seed, group, version):
    file = b.BASE if version == "original" else PIN
    with (
        b.dock.sandbox(file.read_bytes()) as channel,
        b.dock.fixture("dock", seed, group) as fixture,
    ):
        data, moves = b.dock.trial(fixture, channel)
    return dict(data, ok=bool(data["success"]), moves=moves)


def job(spec):
    with patch.object(b, "development", custom), patch.object(b, "do_dock", pin):
        return b.job(spec)


def signature():
    files = [
        CONFIG,
        PIN,
        HERE / "PROTOCOL.md",
        HERE / "run.py",
        b.HERE / "validate.py",
        b.HERE / "gates.py",
    ]
    return dict(
        inputs=b.fingerprint(["receipt", "original", "markers"]),
        extra={str(p.relative_to(b.ROOT)): b.digest(p) for p in files},
        speeds=envelope(),
    )


def run(cases, p):
    with (
        ProcessPoolExecutor(
            6, mp_context=b.multiprocessing.get_context("spawn")
        ) as pool,
        p.open("xb") as f,
        gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as out,
    ):
        for i, row in enumerate(pool.map(job, cases), 1):
            out.write(
                (
                    json.dumps(row, allow_nan=False, default=lambda x: x.item()) + "\n"
                ).encode()
            )
            if i % 100 == 0:
                print(i, len(cases), flush=True)


def draw():
    cases = validate.sample()
    for c in cases:
        if c[1]:
            c[1] += 3 * 2**40
        if c[4][1] != "original":
            c[4] = VERSIONS
    return cases


def main(action):
    path = HERE / ("development" if action == "dev" else "validation")
    lock = path / "freeze.json"
    plan = path / "sample.json"
    output = path / "rows.jsonl.gz"
    if action in ("dev", "freeze"):
        path.mkdir()
        if action == "freeze":
            dev = b.read(HERE / "development/rows.jsonl.gz")
            validate.check(
                len(dev) == 6
                and all(
                    x["result"]["ok"] and not dangerous("chain", x["result"])
                    for x in dev
                )
            )
        b.write(lock, dict(**b.stamp(), signature=signature()))
        if action == "freeze":
            return
    validate.check(json.loads(lock.read_text())["signature"] == signature())
    if action in ("draw", "dev"):
        b.write(
            plan,
            dict(
                **b.stamp(),
                freeze=b.digest(lock),
                cases=draw() if action == "draw" else b.dev_cases(VERSIONS, ["chain"]),
            ),
        )
        if action == "draw":
            return
    data = json.loads(plan.read_text())
    validate.check(data["freeze"] == b.digest(lock))
    cases = data["cases"]
    if action in ("run", "dev"):
        run(cases, output)
    rows = b.read(output)
    if action == "dev":
        for x in rows:
            print(x["name"], x["result"]["ok"], x["result"]["stop"])
        return
    validate.check(json.loads(lock.read_text())["signature"] == signature())
    for x in rows:
        if x["kind"] in ("wire", "chain", "blocked"):
            review.check_order(x)
    results = dict(
        sample=b.digest(plan), rows=b.digest(output), **validate.verify(rows, cases)
    )
    if action == "run":
        b.write(path / "results.json", results)
    else:
        validate.check(results == json.loads((path / "results.json").read_text()))
    print(results["gates"])


if __name__ == "__main__":
    main(sys.argv[1])
