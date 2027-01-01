"""Dry through-order. Reuse the frozen P1 metrology and hinged-cap simulation."""

from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from experiments.p1.v1 import mass, device
from experiments.p1.v1.policies import adaptive
from . import assembly, recovery, transit

GOOD = ("normal", "restart")
FAULT = dict(
    skew="fit",
    sealed="out",
    heavy="mass",
    hard_seat="service",
    record_lost="service",
    locked="service",
    occupied="back",
)


def run(policy, seed, mode):
    r = Random(seed)
    scene = "sealed" if mode == "sealed" else r.choice(transit.GOOD)
    row = dict(
        ok=False, unsafe=False, owner="source", events=[], item=recovery.identity(seed)
    )

    def check(stage, receipt):
        row["events"].append(stage)
        row[stage] = receipt
        row["unsafe"] |= receipt.get("unsafe", False)
        return receipt["ok"]

    if not check(
        "fit",
        assembly.run(
            policy, seed, "skew" if mode == "skew" else r.choice(assembly.GOOD)
        ),
    ):
        return row
    if not check("out", transit.leg(policy, seed, scene)):
        return row
    row["owner"] = "station"
    weight = mass.TARGET + (
        r.uniform(10.1, 11.5) if mode == "heavy" else r.uniform(-7, 7)
    )
    if not check("mass", mass.run(adaptive, seed, r.choice(mass.GOOD), weight)):
        return row

    def perform():
        result = device.run(
            adaptive,
            seed,
            "hard_seat" if mode == "hard_seat" else r.choice(device.GOOD),
        )
        row["device"] = result
        return result["ok"]

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "journal.db"
        recovery.setup(path)
        service = recovery.exchange(
            path,
            policy,
            seed,
            mode if mode in ("restart", "locked", "record_lost") else "normal",
            perform,
        )
        if not check("service", service):
            return row
    if not check(
        "back",
        transit.leg(policy, seed, "occupied" if mode == "occupied" else scene, True),
    ):
        return row
    row.update(ok=True, owner="source")
    return row
