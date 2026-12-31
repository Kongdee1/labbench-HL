"""Open-loop DockV2 diagnostics. Run in a standalone process, with no policy."""

import csv
import gzip
import io
import json
import math
from pathlib import Path
import platform
import subprocess
from unittest.mock import patch

import mujoco
import numpy as np

from experiments.contact.engine import ROOT, TRACE, digest
from experiments.contact.v2.fixtures import DockV2
from labbench import sim
from labbench.api import Action

PIN = "5876f387e03605c8c0834ee77cb9292ff9c4c46c"
ARCHIVE = "experiments/contact/v2/dock/validation/"
# One change at a time. Control targets always last 20 ms.
CONFIGS = ((2, 1), (1, 1), (2, 0.5), (2, 2))


def archived(name):
    return subprocess.check_output(["git", "show", f"{PIN}:{ARCHIVE}{name}"], cwd=ROOT)


def pairs(scores):
    rows = [
        r
        for r in csv.DictReader(io.StringIO(scores.decode()))
        if r["version"] == "v2" and r["group"] in ("sensor", "combined")
    ]
    misses = [r for r in rows if r["reason"] == "incomplete"]
    if len(misses) != 2:
        raise ValueError("Expected two published misses")
    for miss in misses:
        (control,) = [
            r for r in rows if r["seed"] == miss["seed"] and r["reason"] == "ok"
        ]
        if any(miss[k] != control[k] for k in ("x", "y")):
            raise ValueError("Initial XY mismatch")
        yield miss
        yield control


def trace_hash(trace):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(TRACE)
    writer.writerows(trace)
    return digest(buf.getvalue().encode())


def replay(row, actions, dt_ms, stiffness):
    # Scope the simulator's substep count to this standalone diagnostic only.
    with (
        patch.object(sim, "SUBSTEPS", 20 // dt_ms),
        DockV2(int(row["seed"]), row["group"]) as cell,
    ):
        model = cell._model
        geoms = [cell.pin, *cell.walls]
        if model.opt.timestep != 0.002 or not np.all(
            model.geom_solref[geoms] == [0.006, 1]
        ):
            raise ValueError("Unexpected fixture defaults")
        model.opt.timestep = dt_ms / 1000
        model.geom_solref[geoms, 1] = 1 / math.sqrt(stiffness)
        if cell.period_s != 0.020:
            raise ValueError("Control cadence changed")
        deep = []
        kb = None
        for count, *control in actions:
            action = Action(*control)
            for _ in range(count):
                attempt = cell.tries
                cell.apply(action)
                if cell.fault:
                    raise RuntimeError(cell.fault)
                if cell.tries != attempt:
                    deep.clear()
                depth = cell.trace[-1][15]
                if depth >= 0.020:
                    deep.append(
                        (depth, cell.min_clearance, cell.streak, cell.trace[-1][16])
                    )
                if kb is None:
                    for c in cell._data.contact:
                        if (
                            cell.pin in c.geom
                            and cell.walls.intersection(c.geom)
                            and c.efc_address >= 0
                        ):
                            kb = cell._data.efc_KBIP[c.efc_address, :2].tolist()
                            break
        if (
            kb is None
            or cell.steps != int(row["steps"])
            or not math.isclose(cell._data.time, 0.020 * cell.steps)
        ):
            raise ValueError("Missing contact or unexpected replay length")
        sha = trace_hash(cell.trace)
        if (dt_ms, stiffness) == (2, 1) and (
            sha != row["trace_sha256"] or cell.result()["reason"] != row["reason"]
        ):
            raise ValueError("Default trace or verdict differs from archive")
        longest = max((s for _, _, s, _ in deep), default=0)
        deepest = max(deep, key=lambda t: t[0], default=None)
        return dict(
            dt_ms=dt_ms,
            stiffness_factor=stiffness,
            contact_k_b=kb,
            attempts=cell.tries,
            final_deep_samples=len(deep),
            longest_valid_samples=longest,
            span_ms=20 * max(0, longest - 1),
            negative_clearance_samples=sum(c < 0 for _, c, _, _ in deep),
            excess_error_samples=sum(e > 1 for _, _, _, e in deep),
            depth_mm=1000 * deepest[0] if deep else None,
            clearance_at_deepest_um=1e6 * deepest[1] if deep else None,
            min_deep_clearance_um=1e6 * min(c for _, c, _, _ in deep) if deep else None,
            trace_sha256=sha,
        )


def main():
    files = {k: archived(k) for k in ("manifest.json", "scores.csv", "actions.json.gz")}
    original = json.loads(files["manifest.json"])
    for name in (
        "labbench/api.py",
        "labbench/scene.py",
        "labbench/sim.py",
        "labbench/workcell.xml",
        "labbench/task.py",
        "experiments/contact/cells.py",
        "experiments/contact/engine.py",
        "experiments/contact/v2/fixtures.py",
    ):
        if digest((ROOT / name).read_bytes()) != original["files"][name]:
            raise ValueError(f"Fixture differs from the original: {name}")
    moves = json.loads(gzip.decompress(files["actions.json.gz"]))
    cases = []
    for row in pairs(files["scores.csv"]):
        key = f"v2/{row['group']}/{row['seed']}"
        runs = [replay(row, moves[key], *cfg) for cfg in CONFIGS]
        k, b = runs[0]["contact_k_b"]
        for run in runs:
            np.testing.assert_allclose(
                run["contact_k_b"], [k * run["stiffness_factor"], b], rtol=1e-10
            )
        cases.append(
            dict(
                key=key,
                archived_reason=row["reason"],
                archived_sha256=row["trace_sha256"],
                runs=runs,
            )
        )
    print(
        json.dumps(
            dict(
                archive=PIN,
                source_run=original["commit"],
                original_policy=original["programs"]["v2"],
                inputs_sha256={ARCHIVE + k: digest(v) for k, v in files.items()},
                replay_sha256=digest(Path(__file__).read_bytes()),
                platform=platform.platform(),
                python=platform.python_version(),
                mujoco=mujoco.__version__,
                numpy=np.__version__,
                control_ms=20,
                cases=cases,
            ),
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
