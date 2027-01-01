"""Compare wire bytes, not the tuple/list distinction lost when reading JSON."""

import csv
import sys
import io
from contextlib import redirect_stdout
import mujoco as mj
import numpy as np
from experiments.pcr.v2.cell import Cell
from experiments.pcr.v2.model import DT, STEP, SUB
from experiments.pcr.v2.motion import commands
from experiments.pcr.v2.substeps.study import first, main, OLD, OUT, c3

DEST = OUT / "wire.csv"


def compare():
    meta = c3.load(OLD / "report.json")
    with (OUT / "comparison.csv").open() as f:
        evidence = list(csv.DictReader(f))
    results = []
    for baseline, run in zip(first.rows(OLD), evidence, strict=True):
        seed, scene = baseline["seed"], baseline["scene"]
        if (int(run["seed"]), run["scene"]) != (seed, scene):
            raise ValueError("row")
        path = OUT / f"difference-{seed}-{scene}.json"
        if run["unchanged"] == "False":
            repeated = c3.load(path)
            if c3.sha(c3.wire(repeated)) != run["record_sha"]:
                raise ValueError("raw record")
        same = c3.sha(c3.wire(baseline)) == run["record_sha"]
        room = meta["files"][scene + ".npz"] if seed == meta["paired_seeds"][0] else ""
        results.append(
            dict(
                seed=seed,
                scene=scene,
                record_equal=same,
                room_equal=room == run["room_sha"] if room else "n/a",
                operations=len(baseline["operations"]),
                sha256=run["record_sha"],
            )
        )
    return results


def verify(create=False):
    with redirect_stdout(io.StringIO()):
        data = main("verify")
    evidence = compare()
    c3.artifact(DEST, c3.csv_bytes(evidence), not create)
    data["wire_equal"] = sum(r["record_equal"] for r in evidence)
    data["room_equal"] = sum(r["room_equal"] is True for r in evidence)
    return data


def incident(record):
    """Replay a missed placement at solver cadence. Check the final archived pose."""
    last = record["operations"][-1]
    if last["op"] != "place":
        raise ValueError("unexpected diagnostic")
    c = Cell(record["kind"], record["params"])
    rows = []
    for tick, (stage, axes, values) in enumerate(
        commands(c.kind, "place", c.params["bias"], record["fault"]), 1
    ):
        if axes:
            c.d.ctrl[[c.m.actuator(k).id for k in axes]] = values * 0.001
        for step in range(1, SUB + 1):
            mj.mj_step(c.m, c.d)
            if tick == last["steps"]:
                load, bad = c.observe()
                rows.append(
                    dict(
                        seed=record["seed"],
                        kind=record["kind"],
                        fault=record["fault"],
                        phase=stage,
                        tick=tick,
                        substep=step,
                        relative_ms=round(((tick - 1) * DT + step * STEP) * 1000, 3),
                        pair=bad or "",
                        left_N=round(load[0], 7),
                        right_N=round(load[1], 7),
                    )
                )
        if rows:
            break
    with np.load(OLD / "contacts.npz", allow_pickle=False) as archive:
        if not np.array_equal(
            archive[last["track"]][-1, 1:20], c.d.qpos.astype(np.float32)
        ):
            raise ValueError("incident trajectory")
    return rows


def actions():
    for r in first.rows(OLD):
        for o in r["operations"]:
            yield dict(
                seed=r["seed"],
                scene=r["scene"],
                index=o["index"],
                station=o["station"],
                vessel=o["vessel"],
                kind=o["kind"],
                op=o["op"],
                reason=o["reason"],
                start_s=round(o["t"] * DT, 3),
                duration_s=round(o["steps"] * DT, 3),
                min_grip_N=o["min_grip"],
                free_xy_mm=o["free_xy"],
                tilt_deg=o["peak_tilt"],
                end_xy_mm=o["xy"],
                end_angle_deg=o["angle"],
                held_min_deg=o["held_min"],
                sealed_max_deg=o["sealed_max"],
                rim_min_N=o["rim_min"],
                peak_tool_N=o["peak_tool"],
                peak_stop_N=o["peak_stop"],
                track_sha256=o["track"],
            )


def report(create=False):
    data = verify()
    original = c3.load(OLD / "report.json")
    flagged = [r for r in c3.load(OLD / "probes.json") if r["checks"]]
    blobs = {
        "incident.csv": c3.csv_bytes(row for r in flagged for row in incident(r)),
        "actions.csv": c3.csv_bytes(actions()),
    }
    files = {k: c3.artifact(OLD / k, blob, not create) for k, blob in blobs.items()}
    summary = dict(
        basis="Serialized JSON including per-operation trace SHA-256. Compare NPZ bytes for the first paired seed.",
        initial=original["summary"],
        monitored=dict(
            paired=data["jobs"],
            passed=data["checked"],
            same_serialized_trial=data["wire_equal"],
            same_room_npz=data["room_equal"],
            repeat=data["repeat"],
            fresh=data["fresh"],
        ),
        raw_object_check=dict(
            unchanged=data["unchanged"],
            note="Raw Python layout tuple and decoded JSON list compare unequal. See substeps/validation/wire.csv for the serialized comparison.",
        ),
        hashes={
            **files,
            "paired": c3.sha((OLD / "report.json").read_bytes()),
            "monitor": c3.sha((OUT / "report.json").read_bytes()),
            "wire": c3.sha(DEST.read_bytes()),
        },
    )
    c3.artifact(first.HERE / "verification.json", c3.document(summary), not create)
    return summary["monitored"]


if __name__ == "__main__":
    print(
        verify(True)
        if sys.argv[1:] == ["--create"]
        else report(sys.argv[1:] == ["--report"])
    )
