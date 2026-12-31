"""T03-P3 paired study using unchanged P1 scoring, P2.1 control and drift timing."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import csv
import gzip
import hashlib
import json
from pathlib import Path
import platform
import secrets
import sys
from time import monotonic
import numpy as np

HERE = Path(__file__).resolve().parent
P2 = HERE.parent / "p2"
sys.path.insert(0, str(P2))
import followup as old  # noqa: E402
from study import Fixture, TEST, case, frozen, sha, write  # noqa: E402
from metrology import Guard, window  # noqa: E402
from microscope import Head  # noqa: E402

ARMS = ("p21", "nominal", "p3")
EXTRA = {f"pulse{p}_{d}": 500 for p in (2, 3) for d in (5, 10)}
EXTRA.update(beads5=500, beads10=500)
EXTRA.update(
    dict.fromkeys(
        [
            "late1",
            "late2",
            "late3",
            "late4",
            "missing",
            "blocked",
            "miscal",
            "combined",
            "correlated_water",
            "correlated_beads",
        ],
        200,
    )
)
FAULTS = old.FAULTS | {"late5": 5000, "late10": 5000} | EXTRA
CHECKS = dict.fromkeys([*TEST, "late5", "late10"], 200) | dict.fromkeys(EXTRA, 30)


def scenario(root, name, i):
    if name.startswith("beads") and name != "beads" or name == "correlated_beads":
        return case(root + ":" + name, "bursts", i)
    return case(root, name, i)


def drift(condition):
    if condition.startswith("late"):
        return 1, int(condition[4:])
    if condition.startswith("pulse"):
        return tuple(map(int, condition[5:].split("_")))
    if condition in ("beads5", "beads10"):
        return 1, int(condition[5:])
    return (1, 5) if condition == "combined" else (0, 0)


def execute(scene, condition, arm, reserve, frames=None):
    env = Fixture(scene)
    head = Head(scene, condition)
    ref = head.reference()
    legacy = arm == "p21"
    agent = (
        old.ZeroCheck(scene.target, scene.water, reserve)
        if legacy
        else Guard(scene.target, scene.water, reserve, ref, calibrated=arm == "p3")
    )
    pulse, offset = drift(condition)
    active = False
    if condition.startswith("bias"):
        env.s = replace(
            scene, biases=tuple(x + int(condition[4:]) * 1000 for x in scene.biases)
        )
    actions = []
    outcome = "budget"
    for k in range(48):
        panel = env.frame()
        truth = env.ledger.inside_target
        side = head.render(truth, k)
        band = strip = None
        try:
            if legacy:
                action = agent.step(panel, side)
            else:
                band = window(side, scene.water)
                if band is not None:
                    strip = head.capture(truth, k, band[0])
                action = agent.step(panel, band, strip)
        except Exception as e:
            outcome = "exception_" + type(e).__name__
            break
        if frames is not None:
            frames.append(
                (
                    panel,
                    side,
                    strip,
                    ref,
                    action,
                    truth,
                    agent.optical,
                    agent.gap,
                    env.time,
                )
            )
        actions.append(str(action))
        if action in ("accept", "reject"):
            outcome = action
            break
        if action > 0 and env.count + 1 == pulse:
            env.s = replace(
                scene, biases=tuple(x + offset * 1000 for x in scene.biases)
            )
            active = True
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
        active=int(active),
        rho=getattr(agent, "rho", None),
        density_error=None
        if not getattr(agent, "rho", None)
        else round(agent.rho - head.density, 7),
    )


def batch(job):
    root, name, start, size, arms, reserve = job
    rows = []
    for i in range(start, start + size):
        s = scenario(root, name, i)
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
    deps = json.loads((P2 / "zero-freeze.json").read_text())
    if old.hashes() != deps["hashes"]:
        raise ValueError("P2.1 changed")
    files = [
        HERE / f
        for f in (
            "PROTOCOL.md",
            "metrology.py",
            "microscope.py",
            "experiment.py",
            "development.csv.gz",
            "development.json",
        )
    ]
    files.append(P2 / "zero-freeze.json")
    return {str(f.relative_to(HERE.parent)): sha(f) for f in files}


def check():
    cfg = json.loads((HERE / "freeze.json").read_text())
    plan = json.loads((HERE / "manifest.json").read_text())
    if cfg["hashes"] != hashes() or cfg["reserve"] != frozen()["reserve"]:
        raise ValueError("dependency mismatch")
    if plan != dict(
        root=plan["root"],
        test=TEST,
        faults=FAULTS,
        arms=list(ARMS),
        freeze=sha(HERE / "freeze.json"),
    ):
        raise ValueError("plan mismatch")
    return plan


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("develop", "freeze", "draw", "test"))
    parser.add_argument("--out", type=Path, default=HERE / "archive")
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    reserve = frozen()["reserve"]
    cfg = HERE / "freeze.json"
    plan = HERE / "manifest.json"
    if args.phase == "develop":
        info = collect(
            HERE / "development.csv.gz", "P3-dev", CHECKS, ARMS, reserve, args.jobs
        )
        write(HERE / "development.json", info | dict(groups=CHECKS, root="P3-dev"))
    elif args.phase == "freeze":
        files = [
            P2.parent / "panel.py",
            *(P2 / f for f in ("zero.py", "vision.py", "control.py")),
            HERE / "metrology.py",
        ]
        write(
            cfg,
            dict(
                hashes=hashes(),
                reserve=reserve,
                policy_bytes={p.name: p.stat().st_size for p in files},
                python=platform.python_version(),
                numpy=np.__version__,
                platform=platform.platform(),
            ),
        )
    elif args.phase == "draw":
        if json.loads(cfg.read_text())["hashes"] != hashes():
            raise ValueError("dependency mismatch")
        write(
            plan,
            dict(
                root="P3-" + secrets.token_hex(16),
                test=TEST,
                faults=FAULTS,
                arms=ARMS,
                freeze=sha(cfg),
            ),
        )
    else:
        manifest = check()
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
