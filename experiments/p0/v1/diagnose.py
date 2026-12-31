"""Post-validation diagnostics only. No claims added to the sealed counts."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from . import bench as b, validate
from .review import check_order, require
from experiments.dry_handoff.v1.judge import SURFACES, LEFT, RIGHT


def release(row, source):
    # Reproduce the exact public failure and inspect scorer-only contact bits after termination.
    case = next(c for c in source if c[0] == "chain" and c[1] == row["seed"])
    _, mode, start = case[3].split("/")
    with b.development(), TemporaryDirectory() as path:
        scene = b.trial.sample(row["seed"], mode, start)
        m, d = b.trial.create(scene)
        r = b.trial.run_leg(m, d, scene, 0, b.BOX, b.digest(b.BOX), Path(path))
        require(r == row["result"]["log"][-2]["outcome"], "box trace changed")
        with np.load(Path(path) / "0.npz") as record:
            q, flags = record["q"], record["flags"]
    grip = flags & (LEFT | RIGHT)
    raised = np.flatnonzero(
        (grip == 3) & ((flags & SURFACES) == 0) & (q[:, 7] > 0.039)
    )[0]
    first = int(np.flatnonzero(grip[raised:] == 0)[0] + raised)
    touching = np.flatnonzero(grip[first:]) + first
    return dict(
        seed=row["seed"],
        digest=r["digest"],
        reason=r["reason"],
        first_free_ms=first,
        retouch_ms=touching.tolist(),
        flags=grip[touching].tolist(),
    )


def main():
    validate.main("audit")
    rows = b.read(validate.ROWS)
    cases = json.loads(validate.PLAN.read_text())["cases"]
    missing = [r for r in rows if r["kind"] == "blocked" and not r["result"]["ok"]]
    dev = json.loads((b.HERE / "integration/lock.json").read_text())["cases"]
    checks = []
    for r in missing:
        _, seed, _, name, vs = next(c for c in dev if c[3].split("/")[0] == r["name"])
        replay = b.job(("blocked", seed, r["group"], name, vs))
        check_order(replay)
        checks.append(replay)
    bad = [
        release(r, cases)
        for r in rows
        if r["kind"] == "chain" and r["result"]["stop"] == "issue"
    ]
    return dict(
        scope="post-validation diagnostics only", fault_replays=checks, release=bad
    )


if __name__ == "__main__":
    result = main()
    dest = b.HERE / "diagnostics.json"
    print(
        [
            (r["group"], r["result"]["stop"], r["result"]["ok"])
            for r in result["fault_replays"]
        ],
        result["release"],
    )
    with dest.open("x") as f:
        json.dump(result, f, indent=2, default=lambda v: v.item(), allow_nan=False)
        f.write("\n")
