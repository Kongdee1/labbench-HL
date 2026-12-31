"""Public paired T03-P2 experiment. P1 physics, ledger and limits remain frozen."""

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
import subprocess
import sys
from time import monotonic
import numpy as np

HERE = Path(__file__).resolve().parent
P1 = HERE.parent
sys.path.insert(0, str(P1))
from plant import Fixture, GROUPS, FAULTS, sample  # noqa: E402
import a4  # noqa: E402
from optics import Camera  # noqa: E402
from control import Controller  # noqa: E402

CANDIDATES = (200, 300, 400)
ARMS = ("a4", "meter", "vision")
EXTRA = (
    "bias5",
    "bias10",
    "bias20",
    "bias40",
    "bias80",
    "occluded",
    "scale",
    "all_beads",
)
DEV = {g: 2000 if g == "bursts" else 250 for g in GROUPS}
CHECK = {"all": 100, "all_beads": 100, "occluded": 100}
TEST = {g: 5000 for g in GROUPS}
FAULT = {g: 5000 if g == "all" else 200 for g in FAULTS + EXTRA}


def case(root, name, index):
    key = f"T03-P2:{root}:{name}:{index}"
    bits = int.from_bytes(hashlib.sha256(key.encode()).digest()[:16], "big")
    seed = (((2 if root == "dev" else 3) << 128) | bits) << 16
    base = name if name in GROUPS else "bursts" if name == "all_beads" else "water"
    fault = name if name in FAULTS else "all" if name == "all_beads" else ""
    return sample(base, seed, True, fault)


def execute(scene, condition, arm, reserve, frames=None):
    env = Fixture(scene)
    camera = Camera(scene.seed, scene.water, condition) if arm == "vision" else None
    agent = Controller(scene.target, scene.water, reserve, camera=camera is not None)
    legacy = a4.control(scene.target, scene.water) if arm == "a4" else None
    actions = []
    outcome = "budget"
    # An extra diagnostic changes only common offsets after the initial tare.
    if condition.startswith("bias"):
        delta = int(condition[4:]) * 1000
        env.s = replace(scene, biases=tuple(x + delta for x in scene.biases))
    for k in range(48):
        panel = env.frame()
        truth = env.ledger.inside_target
        side = camera.render(truth, k) if camera else None
        try:
            action = legacy(panel) if legacy else agent.step(panel, side)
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
            tag = arm if isinstance(arm, str) else f"v{arm}"
            kind = "vision" if isinstance(arm, int) else arm
            result = execute(s, name, kind, arm if isinstance(arm, int) else reserve)
            rows.append(dict(group=name, index=i, arm=tag, **result))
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


def rank(path):
    with gzip.open(path, "rt") as file:
        rows = list(csv.DictReader(file))
    scores = {}
    for arm in ("a4", *(f"v{x}" for x in CANDIDATES)):
        group = [r for r in rows if r["arm"] == arm]
        assert len(group) == sum(DEV.values())
        scores[arm] = [
            sum(int(r["false_accept"]) for r in group),
            -sum(int(r["ok"]) for r in group if r["group"] == "bursts"),
            -sum(int(r["ok"]) for r in group),
            sum(int(r["false_reverse"]) for r in group),
            sum(abs(int(r["error"])) for r in group) / len(group),
        ]
    return min(CANDIDATES, key=lambda x: scores[f"v{x}"]), scores


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hashes():
    files = [
        HERE / p
        for p in (
            "PROTOCOL.md",
            "study.py",
            "control.py",
            "vision.py",
            "optics.py",
            "development.csv.gz",
            "checks.csv.gz",
            "development.json",
        )
    ]
    files.extend(
        P1 / p for p in ("a4.py", "plant.py", "panel.py", "analyze.py", "freeze.json")
    )
    files.append(P1.parents[1] / "labbench/gravimetry.py")
    return {str(p.relative_to(P1.parents[1])): sha(p) for p in files}


def write(path, info):
    with path.open("x") as file:
        json.dump(info, file, indent=2)
        file.write("\n")


def frozen():
    cfg = json.loads((HERE / "freeze.json").read_text())
    if (
        cfg["hashes"] != hashes()
        or rank(HERE / "development.csv.gz")[0] != cfg["reserve"]
    ):
        raise ValueError("frozen dependency or selection changed")
    return cfg


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["develop", "freeze", "draw", "test"])
    parser.add_argument("--out", type=Path, default=HERE / "archive")
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    path = HERE / "development.csv.gz"
    if args.phase == "develop":
        info = collect(path, "dev", DEV, ("a4", *CANDIDATES), None, args.jobs)
        winner, scores = rank(path)
        print(winner, scores, flush=True)
        checks = collect(
            HERE / "checks.csv.gz", "dev", CHECK, ("vision",), winner, args.jobs
        )
        write(HERE / "development.json", dict(info=info, scores=scores, checks=checks))
    elif args.phase == "freeze":
        winner, scores = rank(path)
        write(
            HERE / "freeze.json",
            dict(
                reserve=winner,
                scores=scores,
                hashes=hashes(),
                source=subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=HERE, text=True
                ).strip(),
                policy_bytes={
                    p.name: p.stat().st_size
                    for p in (P1 / "panel.py", HERE / "control.py", HERE / "vision.py")
                },
                python=platform.python_version(),
                numpy=np.__version__,
                platform=platform.platform(),
            ),
        )
    elif args.phase == "draw":
        frozen()
        write(
            HERE / "manifest.json",
            dict(
                root=secrets.token_hex(16),
                test=TEST,
                faults=FAULT,
                freeze=sha(HERE / "freeze.json"),
                arms=ARMS,
            ),
        )
    else:
        cfg = frozen()
        manifest = json.loads((HERE / "manifest.json").read_text())
        if (
            manifest["freeze"] != sha(HERE / "freeze.json")
            or manifest["test"] != TEST
            or manifest["faults"] != FAULT
            or manifest["arms"] != list(ARMS)
        ):
            raise ValueError("manifest mismatch")
        args.out.mkdir(exist_ok=False)
        for name, groups in [("test", TEST), ("faults", FAULT)]:
            record = collect(
                args.out / (name + ".csv.gz"),
                manifest["root"],
                groups,
                ARMS,
                cfg["reserve"],
                args.jobs,
            )
            write(
                args.out / (name + ".json"),
                record | dict(manifest=sha(HERE / "manifest.json")),
            )


if __name__ == "__main__":
    main()
