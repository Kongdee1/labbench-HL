"""Public bench-v1 development adapters and migration boundary."""

import csv
import json
import numpy as np
import pytest
from experiments.contact.v2 import fixtures
from experiments.contact.v3 import model, motion
from experiments.dry_handoff.v1 import physics, trial
from experiments.standard_parts.v1 import cell as c, stations
from experiments.standard_parts.v1.run import digest
from labbench import sim, scene


def test_parts_and_originals_restored_on_failure():
    old = (scene.ROOT, fixtures.ROOT, physics.xml, trial.LOW, sim.SPEED)
    previous = model.G.copy(), model.D.copy()
    with pytest.raises(RuntimeError, match="test abort"), c.development():
        dry, _ = physics.create(physics.sample(701, "nominal", "A"))
        for m, maximum, force in [
            (scene.build(701), 36, 12),
            (fixtures.build(fixtures.Assembly(0, 0)), 36, 12),
            (dry, 46, 6),
            (model.make("p96", model.Variation(), 0.001), 46, 5),
        ]:
            assert np.allclose(m.geom("palm").size, [0.055, 0.023, 0.035])
            assert np.allclose(m.actuator_ctrlrange[3:] * 1000, [[3, maximum]] * 2)
            assert np.allclose(m.actuator_forcerange[3:], [[-force, force]] * 2)
        assert np.allclose(sim.SPEED, c.SPEED / 1000)
        assert np.allclose(physics.SPEED, [0.12, 0.12, 0.018, 0.05])
        assert np.allclose(trial.HIGH, [0.25, 0.25, 0.2, 0.092])
        with pytest.raises(ValueError):
            physics.ramp(physics.HOME, np.array([0, 0, 0.08, 0.093]), 0)
        raise RuntimeError("test abort")
    assert all(
        a is b
        for a, b in zip(
            old, (scene.ROOT, fixtures.ROOT, physics.xml, trial.LOW, sim.SPEED)
        )
    )
    assert previous == (model.G, model.D)


def test_six_empty_parts_and_legacy_dimensions():
    gaps = []
    for name in model.PARTS:
        gaps.extend(round(a.gap * 1000, 3) for _, a, _ in motion.plan(name))
    assert c.LOW[3] <= min(gaps) == 7.6
    assert c.HIGH[3] >= max(gaps) == 91.5
    assert c.TOOLS["tray"]["footprint_mm"][0] > c.HIGH[3]
    a = fixtures.Assembly(0, 0)
    assert [a.pin_x, a.pin_y, a.length, a.chamfer, a.hole_x] == [
        *c.TOOLS["pin"]["section_mm"],
        60,
        0.8,
        12,
    ]
    assert model.A["travel"] == c.A["travel_mm"]
    assert model.A["max_z_speed"] == c.A["max_z_mm_s"]
    instruments = json.loads((c.ROOT / "library/instruments/v1.json").read_text())
    assert instruments["wxs"]["spec"]["capacityG"] == c.TOOLS["meter"]["gross_g"]


@pytest.mark.parametrize(
    "change,decision",
    [
        ({}, "eligible"),
        ({"mass_g": 220.001}, "mass"),
        ({"mass_g": float("nan")}, "mass"),
        ({"mass_g": -1}, "mass"),
        ({"verified": False}, "hold"),
        ({"fresh": False}, "hold"),
        ({"unique": False}, "hold"),
        ({"ready": False}, "hold"),
        ({"observed": "B"}, "identity"),
        ({"tool": "step"}, "unsupported"),
        ({"task": "T07"}, "unsupported"),
        ({"task": "T06-store", "tool": "tray"}, "dedicated_check"),
        ({"task": "DH1", "tool": "flat", "mass_g": 801}, "mass"),
    ],
)
def test_receipt(change, decision):
    order = dict(
        task="T03-precision",
        tool="meter",
        order="A",
        observed="A",
        fresh=True,
        ready=True,
        unique=True,
        verified=True,
        mass_g=220,
    )
    assert stations.receipt(**(order | change)) == decision


def test_records_and_rejections():
    data, extra = (
        json.loads((c.HERE / file).read_text())
        for file in ("development.json", "stations.json")
    )
    assert data["config"] == extra["config"] == digest(c.CONFIG)
    for row in data["contact"] + extra["dock"]:
        file = {"v2": stations.contact.HERE, "bench": c.HERE, "short": c.HERE}[
            row["version"]
        ] / (row["task"] + ".py" if "task" in row else "dock_short.py")
        assert digest(file) == row["sha256"]
        if row["group"] == "blackout":
            assert not row["raised"] and not row["success"]
    for row in data["handoff"]:
        if row["group"] in ("occupied", "wrong"):
            assert row["ok"] and not row["legs"][0]["moves"]
    source = c.ROOT / "experiments/multilevel/v3/comparison.csv"
    assert digest(source) == extra["source"]
    with source.open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(extra["history"]) == 63
    for row, stored in zip(rows, extra["history"]):
        assert stations.transfer(row) == stored["decision"]
        if int(row["v3_checks"]) != 3 or int(row["v3_collision_pairs"]):
            assert stored["decision"] != "eligible"
    for row in extra["meter"]["rows"]:
        assert np.all(np.asarray(row["peak_mm_s"]) <= c.SPEED[:3] + 1e-5)
    assert {
        r["fault"]
        for r in extra["meter"]["rows"]
        if r["accepted"] and not r["audit_ok"]
    } == {"blind"}


def test_limited_hinge_and_cad():
    result = stations.hinge()
    limited = [r for r in result if r["variant"] == "LimitedCycle"]
    assert len(limited) == 6
    assert all(np.all(np.asarray(r["peak_mm_s"]) <= c.SPEED[:3]) for r in limited)
    assert {"prestop", "not_latched", "rebounded"} <= {r["stop"] for r in limited}
    checks = json.loads((c.HERE / "cad/checks.json").read_text())
    assert all(
        digest(c.CONFIG.parent / name) == value
        for name, value in checks["sources"].items()
    )
    assert all(r["lower_mm"] > 0 for r in checks["sweep"].values())


def test_bill_of_materials():
    with c.CONFIG.with_suffix(".csv").open() as f:
        rows = list(csv.DictReader(f))
    items = {r["编号"]: r for r in rows}
    assert len(items) == len(rows) == 17
    for row in rows:
        src = row["来源或仓库路径"]
        assert src.startswith("https://") or (c.ROOT / src).is_file()
        assert int(row["数量"]) > 0
    assert items["A01"]["型号或尺寸mm"] == c.A["kit"]
    assert c.G["sku"] in items["A02"]["型号或尺寸mm"]
    assert items["B02"]["数量"] == items["B03"]["数量"] == "2"
