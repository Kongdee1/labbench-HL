"""P4.1 fresh validation plus paired, irregular-texture sensitivity."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import replace
import gzip
import hashlib
import json
import numpy as np
from pathlib import Path
import secrets
from time import monotonic
import run_p4 as base
from run_p4 import (
    HERE,
    Station,
    TEST,
    FAULTS,
    Fixture,
    Guard,
    Dual,
    sha,
    write,
    chosen,
    frozen,
    p3,
)
from adaptive import Adaptive

PLAN = HERE / "verify-manifest.json"
FREEZE = HERE / "verify-freeze.json"
STRESS = {
    law + suffix: 200
    for law in ("uniform", "gaussian", "skewed")
    for suffix in ("_0", "_5")
}
PHASES = {
    "test": (TEST, ("p41",)),
    "faults": (FAULTS, ("p41",)),
    "patches": (STRESS, ("p3", "p4", "p41")),
}


def scenario(root, g, i):
    if g in STRESS:
        return base.scenario(root + ":" + g, "correlated_beads", i)
    return base.scenario(root, g, i)


class PatchStation(Station):
    """Independent fine view of the same volume with irregularly spaced ridges."""

    def snapshot(self, truth, k):
        side, band, strip = super().snapshot(truth, k)
        if not truth or not band:
            return side, band, strip
        h = self.head
        rng = np.random.default_rng(h.seed + 0x3500 + k)
        lengths = rng.integers(8, 25, 120)
        u = rng.random(len(lengths))
        if self.group.startswith("uniform"):
            patches = (2 * u - 1) * np.sqrt(3)
        elif self.group.startswith("gaussian"):
            patches = rng.normal(size=len(u))
        else:
            patches = -np.log1p(-u) - 1
        x = np.linspace(-1, 1, 896)
        noise = 14 * np.repeat(patches, lengths)[:896]
        signal = rng.uniform(-25, 25) * x - rng.uniform(15, 35) * (
            x * x - (x * x).mean()
        )
        height = 16 * truth / h.density / h.area * h.px_per_mm
        edge = 112 + band[0] - np.rint(height + signal + noise)
        pixels = np.where(np.arange(224)[:, None] < edge, h.bright, h.dark).astype(
            "uint8"
        )
        return side, band, pixels.tobytes()


def execute(scene, condition, arm, reserve, power, frames=None, station=None):
    env = Fixture(scene)
    st = station or (PatchStation if condition in STRESS else Station)(scene, condition)
    legacy = arm == "p3"
    agent = (
        Guard(scene.target, scene.water, reserve, st.a)
        if legacy
        else (Adaptive if arm == "p41" else Dual)(
            scene.target, scene.water, reserve, power if arm in ("p4", "p41") else 0
        )
    )
    pulse, offset = p3.drift(condition)
    if condition in ("online", "common", "corr5", "corr10"):
        pulse, offset = 1, 10 if condition == "corr10" else 5
    if condition in STRESS and condition.endswith("_5"):
        pulse, offset = 1, 5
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
        station = (PatchStation if name in STRESS else Station)(s, name)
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


def hashes():
    base.check()
    return {
        f: sha(HERE / f)
        for f in (
            "VERIFY.md",
            "verify.py",
            "adaptive.py",
            "freeze.json",
            "manifest.json",
            "texture-check.json",
        )
    }


def check():
    assert hashes() == json.loads(FREEZE.read_text())["hashes"]
    plan = json.loads(PLAN.read_text())
    assert plan == dict(
        root=plan["root"], phases=json.loads(json.dumps(PHASES)), freeze=sha(FREEZE)
    )
    return plan


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("freeze", "draw", "test"))
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--out", type=Path, default=HERE / "validation")
    args = parser.parse_args()
    if args.command == "freeze":
        write(
            FREEZE,
            dict(
                hashes=hashes(),
                policy_bytes=sum(
                    json.loads((HERE / "freeze.json").read_text())[
                        "policy_bytes"
                    ].values()
                )
                + (HERE / "adaptive.py").stat().st_size,
            ),
        )
    elif args.command == "draw":
        assert hashes() == json.loads(FREEZE.read_text())["hashes"]
        write(
            PLAN,
            dict(
                root="P41-" + secrets.token_hex(16), phases=PHASES, freeze=sha(FREEZE)
            ),
        )
    else:
        plan = check()
        args.out.mkdir(exist_ok=False)
        for name, (groups, arms) in PHASES.items():
            info = collect(
                args.out / (name + ".csv.gz"),
                plan["root"],
                groups,
                arms,
                frozen()["reserve"],
                args.jobs,
            )
            write(args.out / (name + ".json"), info | dict(manifest=sha(PLAN)))


if __name__ == "__main__":
    main()
