"""Paired P4 replay on frozen P3 trajectories with additional standard and optical stress groups."""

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
P3 = HERE.parent / "p3"
sys.path.insert(0, str(P3))
import experiment as p3  # noqa: E402
from experiment import TEST, Fixture, Guard, frozen, sha, write  # noqa: E402
from dual import Dual, profile  # noqa: E402
from standards import Station  # noqa: E402

ARMS = ("p3", "dual", "p4")
FAULTS = p3.FAULTS | dict(
    combined=5000,
    online=5000,
    correlated_beads=5000,
    corr5=1000,
    corr10=1000,
    bad_b=200,
    lost_b=200,
    common=200,
    static=200,
    skew=200,
)
CHECKS = dict.fromkeys(
    [*TEST, "combined", "online", "correlated_beads", "corr5", "corr10"], 100
)
POWERS = (8, 32, 128)


def scenario(root, g, i):
    if g in ("static", "skew", "corr5", "corr10"):
        return p3.scenario(root + ":" + g, "correlated_beads", i)
    return p3.scenario(root, g, i)


def select():
    errors = {p: [] for p in POWERS}
    for i in range(500):
        s = scenario("P4-fit", "correlated_beads", i)
        station = Station(s, "correlated_beads")
        _, band, strip = station.snapshot(s.target, 3)
        agent = Dual(s.target, False, 200, 0)
        agent.step(Fixture(s).frame(), band, strip, station.a, station.b)
        for power in POWERS:
            mass, fit = profile(strip, band, agent.rho, power)
            errors[power].append(abs(mass - s.target))
    scores = {p: (sorted(e)[494], sum(e) / len(e)) for p, e in errors.items()}
    winner = min(scores, key=scores.get)
    write(
        HERE / "selection.json",
        dict(root="P4-fit", scores=scores, power=winner, errors_ug=errors),
    )
    print(scores, winner)


def execute(scene, condition, arm, reserve, power, frames=None, station=None):
    env = Fixture(scene)
    st = station or Station(scene, condition)
    legacy = arm == "p3"
    agent = (
        Guard(scene.target, scene.water, reserve, st.a)
        if legacy
        else Dual(scene.target, scene.water, reserve, power if arm == "p4" else 0)
    )
    pulse, offset = p3.drift(condition)
    if condition in ("online", "common", "corr5", "corr10"):
        pulse, offset = 1, 10 if condition == "corr10" else 5
    active = False
    if condition.startswith("bias"):
        env.s = replace(
            scene, biases=tuple(x + int(condition[4:]) * 1000 for x in scene.biases)
        )
    actions = []
    outcome = "budget"
    for k in range(48):
        truth = env.ledger.inside_target
        panel = env.frame()
        side, band, strip = st.snapshot(truth, k)
        a = st.running_a if active else st.a
        try:
            if legacy:
                action = agent.step(panel, band, strip)
            else:
                action = agent.step(panel, band, strip, a, st.b)
        except Exception as exc:
            outcome = "exception_" + type(exc).__name__
            break
        if frames is not None:
            frames.append(
                (
                    panel,
                    side,
                    strip,
                    a,
                    st.b,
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
        rho_a=getattr(agent, "a", None),
        rho_b=getattr(agent, "b", None),
        fits=getattr(agent, "fits", 0),
        extra=getattr(agent, "extra", 0),
        rho=getattr(agent, "rho", None),
        density_error=None
        if not getattr(agent, "rho", None)
        else round(agent.rho - st.head.density, 7),
    )


def batch(job):
    root, name, start, size, arms, reserve, power = job
    rows = []
    for i in range(start, start + size):
        s = scenario(root, name, i)
        station = Station(s, name)
        for arm in arms:
            result = execute(s, name, arm, reserve, power, station=station)
            rows.append(dict(group=name, index=i, arm=arm, **result))
    return rows


def collect(path, root, groups, arms, reserve, jobs):
    power = chosen()
    plans = [
        (root, g, k, min(n - k, 100), arms, reserve, power)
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


def chosen():
    record = json.loads((HERE / "selection.json").read_text())
    scores = {
        int(p): (sorted(e)[494], sum(e) / len(e))
        for p, e in record["errors_ug"].items()
    }
    if min(scores, key=scores.get) != record["power"]:
        raise ValueError("inconsistent selection")
    return record["power"]


def hashes():
    if p3.hashes() != json.loads((P3 / "freeze.json").read_text())["hashes"]:
        raise ValueError("P3 changed")
    files = [
        HERE / f
        for f in (
            "PROTOCOL.md",
            "dual.py",
            "standards.py",
            "run_p4.py",
            "selection.json",
            "development.csv.gz",
            "development.json",
        )
    ]
    files.append(P3 / "freeze.json")
    return {str(f.relative_to(HERE.parent)): sha(f) for f in files}


def check():
    cfg = json.loads((HERE / "freeze.json").read_text())
    plan = json.loads((HERE / "manifest.json").read_text())
    if (
        cfg["hashes"] != hashes()
        or cfg["reserve"] != frozen()["reserve"]
        or cfg["power"] != chosen()
    ):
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
    parser.add_argument(
        "phase", choices=("select", "develop", "freeze", "draw", "test")
    )
    parser.add_argument("--out", type=Path, default=HERE / "archive")
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    reserve = frozen()["reserve"]
    cfg = HERE / "freeze.json"
    plan = HERE / "manifest.json"
    if args.phase == "select":
        select()
    elif args.phase == "develop":
        info = collect(
            HERE / "development.csv.gz", "P4-dev", CHECKS, ARMS, reserve, args.jobs
        )
        write(HERE / "development.json", info | dict(groups=CHECKS, root="P4-dev"))
    elif args.phase == "freeze":
        files = [
            p3.P2.parent / "panel.py",
            *(p3.P2 / f for f in ("zero.py", "vision.py", "control.py")),
            P3 / "metrology.py",
            HERE / "dual.py",
        ]
        write(
            cfg,
            dict(
                hashes=hashes(),
                power=chosen(),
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
                root="P4-" + secrets.token_hex(16),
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
