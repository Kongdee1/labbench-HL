"""Independent P2.1 validation using the unchanged P1 fixture and P2 camera."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import csv
import gzip
import hashlib
import json
from pathlib import Path
import secrets
from time import monotonic

from study import (
    HERE,
    Fixture,
    Controller,
    Camera,
    TEST,
    FAULT,
    case,
    frozen,
    sha,
    write,
)
from zero import ZeroCheck

ARMS = ("vision", "zero", "guard")
FAULTS = FAULT | {f"late{x}": 5000 if x == 120 else 200 for x in (5, 10, 20, 120)}
CHECKS = dict.fromkeys(("water", "all", "late120", "bias5"), 100)


def execute(scene, condition, arm, reserve, frames=None):
    env = Fixture(scene)
    camera = Camera(scene.seed, scene.water, condition) if arm != "zero" else None
    cls = Controller if arm == "vision" else ZeroCheck
    agent = cls(scene.target, scene.water, reserve, camera=camera is not None)
    actions = []
    outcome = "budget"
    delta = int(condition[4:]) * 1000 if condition.startswith("late") else 0
    # An extra diagnostic changes only common offsets after the initial tare.
    if condition.startswith("bias"):
        delta = int(condition[4:]) * 1000
        env.s = replace(scene, biases=tuple(x + delta for x in scene.biases))
    for k in range(48):
        panel = env.frame()
        truth = env.ledger.inside_target
        side = camera.render(truth, k) if camera else None
        try:
            action = agent.step(panel, side)
        except Exception as e:
            outcome = "exception_" + type(e).__name__
            break
        if frames is not None:
            frames.append(
                (panel, side, action, truth, agent.optical, agent.gap, env.time)
            )
        actions.append(str(action))
        if action in ("accept", "reject"):
            outcome = action
            break
        if delta and action > 0:
            env.s = replace(scene, biases=tuple(x + delta for x in scene.biases))
            delta = 0
        error = env.advance(action)
        if error:
            outcome = error
            break
    fine, wide = env.score(500), env.score(100)
    accepted = outcome == "accept"
    return dict(
        target=scene.target,
        water=int(scene.water),
        ok=int(accepted and not fine),
        wide=int(accepted and not wide),
        error=env.ledger.inside_target - scene.target,
        time=round(env.time, 4),
        moves=env.count + env.reverse,
        waits=env.waits,
        waste=env.waste,
        false_accept=int(accepted and bool(fine)),
        false_reverse=int(env.false_reverse),
        outcome=outcome,
        flags="|".join(fine),
        actions=" ".join(actions),
        veto=agent.veto,
        optical=agent.optical,
        gap=agent.gap,
    )


def batch(job):
    root, name, start, size, arms, reserve = job
    rows = []
    for i in range(start, start + size):
        s = case(root, name, i)
        for arm in arms:
            result = execute(s, name, arm, reserve)
            rows.append(dict(group=name, index=i, arm=arm, **result))
    return rows


def collect(path, root, groups, arms, reserve, jobs):
    plans = [
        (root, g, k, min(n - k, 100), arms, reserve)
        for g, n in groups.items()
        for k in range(0, n, 100)
    ]
    start = monotonic()
    with ProcessPoolExecutor(jobs) as pool, gzip.open(path, "xt", newline="") as file:
        count = 0
        for rows in pool.map(batch, plans):
            if not count:
                writer = csv.DictWriter(
                    file, fieldnames=list(rows[0]), lineterminator="\n"
                )
                writer.writeheader()
            writer.writerows(rows)
            count += len(rows)
    if count != sum(groups.values()) * len(arms):
        raise ValueError("incomplete assignment")
    info = dict(
        rows=count,
        seconds=round(monotonic() - start, 3),
        jobs=jobs,
        sha256=hashlib.sha256(gzip.open(path, "rb").read()).hexdigest(),
    )
    print(path.name, info, flush=True)
    return info


def hashes():
    return {
        f: sha(HERE / f)
        for f in (
            "ZERO.md",
            "zero.py",
            "followup.py",
            "freeze.json",
            "precheck.csv.gz",
            "precheck.json",
        )
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["develop", "freeze", "draw", "test"])
    parser.add_argument("--out", type=Path, default=HERE / "validation")
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    reserve = frozen()["reserve"]
    cfg = HERE / "zero-freeze.json"
    plan = HERE / "zero-manifest.json"
    if args.phase == "develop":
        info = collect(
            HERE / "precheck.csv.gz", "zero-dev", CHECKS, ("guard",), reserve, args.jobs
        )
        write(HERE / "precheck.json", info)
    elif args.phase == "freeze":
        write(
            cfg,
            dict(
                hashes=hashes(),
                policy_bytes=sum(frozen()["policy_bytes"].values())
                + (HERE / "zero.py").stat().st_size,
            ),
        )
    elif json.loads(cfg.read_text())["hashes"] != hashes():
        raise ValueError("follow-up dependencies changed")
    elif args.phase == "draw":
        write(
            plan,
            dict(
                root="zero-" + secrets.token_hex(16),
                test=TEST,
                faults=FAULTS,
                arms=ARMS,
                freeze=sha(cfg),
            ),
        )
    else:
        manifest = json.loads(plan.read_text())
        if manifest != dict(
            root=manifest["root"],
            test=TEST,
            faults=FAULTS,
            arms=list(ARMS),
            freeze=sha(cfg),
        ):
            raise ValueError("manifest mismatch")
        args.out.mkdir(exist_ok=False)
        for name, groups in [("test", TEST), ("faults", FAULTS)]:
            info = collect(
                args.out / (name + ".csv.gz"),
                manifest["root"],
                groups,
                ARMS,
                reserve,
                args.jobs,
            )
            write(args.out / (name + ".json"), info | dict(manifest=sha(plan)))


if __name__ == "__main__":
    main()
