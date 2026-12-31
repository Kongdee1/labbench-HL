import csv
import hashlib
import json
from collections import Counter
from math import degrees, radians

import pytest

from experiments.contact.v7.model import CFG, HERE, Leaf, RackCap
from experiments.contact.v7.cycle import Cycle, DWELL, DT


def test_passive_contact_changes_direction_and_clears():
    leaf = Leaf()
    assert leaf.deflection(0) == 0
    assert leaf.deflection(radians(96)) == pytest.approx(0.6)
    assert leaf.deflection(radians(110)) == 0
    assert leaf.response(radians(85))[0] < 0 < leaf.response(radians(107))[0]
    assert leaf.xyz[0] - 1.5 > 5.7


@pytest.mark.parametrize("dt", [0.005, 0.0025, 0.001])
def test_free_hinge_can_cross_weak_leaf_without_a_software_stop(dt):
    for leaf, target in [
        (None, 75.0),
        (Leaf(bite=0.2), 75.0),
        (Leaf(friction=0), 108.87),
        (Leaf(), 108.87),
    ]:
        cap = RackCap(20, 75, 0.25, leaf)
        cap.latched = False
        cap.angle = radians(110)
        for _ in range(round(DWELL / dt)):
            f, _ = cap.step((-25, 0, 38), dt=dt)
            assert f == 0.0
        assert degrees(cap.angle) == pytest.approx(target, abs=0.1)


def test_independent_dwell_and_return():
    case = ((0.5, 0.5, 0.5), 20, 75, 0.25)
    log = []
    success = Cycle(case, Leaf(), CFG["seed"], log).run(27)
    assert success["stop"] == "ok" and success["closed"]
    away = [row for row in log if row[0] == "away"]
    assert len(away) == round(DWELL / DT)
    assert all(r[1] == -25 and r[5] == 0 and r[4] >= 90 for r in away)
    assert min(r[4] for r in log if r[0] == "check") == 0.0
    assert Cycle(case, None, CFG["seed"]).run(27)["stop"] == "rebounded"
    hard = Cycle(case, Leaf(), CFG["seed"]).run(60)
    assert hard["stop"] == "not_latched" and hard["down_deg"] == 0
    assert hard["final_deg"] > 1
    stopped = Cycle((case[0], 35, 75, 0.25), Leaf(), CFG["seed"]).run(27)
    assert stopped["stop"] == "prestop" and "held" not in stopped


def test_pairing_cad_and_run_integrity():
    report = json.loads((HERE / "summary.json").read_text())
    cad = json.loads((HERE / "cad.json").read_text())
    for source in (report, cad):
        for name, digest in source["hashes"].items():
            assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest
    assert cad["angles"] == 131 and cad["overlap_mm3"] < 1e-5
    assert cad["touch"] == list(range(83, 110))
    with (HERE / "cycles.csv").open() as f:
        runs = list(csv.DictReader(f))
    for group, expected in report["results"].items():
        rows = [r for r in runs if r["group"] == group]
        assert len(rows) == expected["n"]
        assert Counter(r["stop"] for r in rows) == expected["stop"]
    bare, leaf = ([r for r in runs if r["group"] == g] for g in ("bare", "leaf"))
    assert len(bare) == len(leaf) == 420
    for a, b in zip(bare, leaf):
        assert all(
            a[k] == b[k]
            for k in ("offset", "index", "rest_deg", "tau_s", "release_N", "seat_N")
        )
    assert sum(r["stop"] == "ok" for r in leaf) == 336
    assert sum(r["stop"] == "rebounded" for r in bare) == 112
