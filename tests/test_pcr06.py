"""Pre-freeze checks on development inputs only."""

from dataclasses import replace
from math import pi
import mujoco as mj
import numpy as np
import pytest
from experiments.pcr.v6 import model, bench
from experiments.pcr.v6.cell import Cell, gate, TARGET
from experiments.pcr.v6.matrix import DEV, matrix
from experiments.pcr.v6.audit import check
from experiments.pcr.v6.run import fixture
from experiments.pcr.v5.model import Fit
from experiments.pcr.v5.study import fixture as geometry


def test_bin_edges_and_no_remachining():
    for shift, expected in [(-0.015, 0.010), (0, 0.0125), (0.015, 0.015)]:
        a = Fit(channel=shift, rail=0.001)
        assert model.select("pcr200", a) == replace(a, channel=expected)
        assert model.select("ep15", a) == a
    with pytest.raises(ValueError):
        model.select("pcr200", Fit(rail=0.011))


def test_independent_axis_and_marks():
    ref = [[-16, 0, 0], [16, 0, 0]]
    assert gate(TARGET, model.estimate(ref, 2)) == "ok"
    assert gate(TARGET - 0.36, model.estimate(ref, 2)) == "encoder"
    assert gate(None, model.estimate(ref, 2)) == "encoder"
    for pts, t in [
        (None, 1),
        (ref, 4),
        ([[0, 0, 0], [1, 0, 0]], 1),
        (np.add(ref, [0, 0.08, 0]), 2),
    ]:
        assert gate(TARGET, model.estimate(pts, t)) == "datum"


@pytest.mark.parametrize("v", ["back", "round"])
def test_actual_solids_and_private_drive(v):
    params = geometry(DEV, "pcr200")
    a = Cell("pcr200", params, v)
    b = Cell("pcr200", params, v, wear=0.015, hz=40, pose=(0.25, 0, 0, 0))
    assert b.preflight() == "datum"
    assert a.preflight() == "ok"
    assert a.m.nu == b.m.nu == 5 and a.m.na == 4 and a.m.nmocap == 2
    assert a.m.actuator("pin").dyntype[0] == mj.mjtDyn.mjDYN_NONE
    for name in model.AXES:
        assert b.m.actuator(name).dynprm[0] == pytest.approx(1 / (2 * pi * 40))
    assert b.m.geom("beak").size[0] == pytest.approx(a.m.geom("beak").size[0] - 15e-6)
    assert b.m.geom("beak").friction[0] < a.m.geom("beak").friction[0]
    assert b.m.geom("cheek0").size[1] < a.m.geom("cheek0").size[1]
    assert b.m.geom("keeper0").pos[2] > a.m.geom("keeper0").pos[2]
    assert b.d.geom("guide0").xpos[0] - a.d.geom("guide0").xpos[0] == pytest.approx(
        0.00025
    )
    with pytest.raises(PermissionError):
        next(b.run("place"))
    assert Cell("pcr200", params, v, wear=0.04).preflight() == "wear"


def test_identification_and_reject_unusable_signals():
    t = np.arange(1000) / 1000
    x = 2 * pi * t * 20
    r = bench.measure(t, np.sin(x), 0.5 * np.sin(x - pi / 3) + 3, 20)
    assert r["gain"] == pytest.approx(0.5)
    assert r["phase_deg"] == pytest.approx(-60)
    assert 20 < bench.crossing([10, 20, 40], [1, 0.85, 0.45]) < 40
    assert bench.crossing([10, 20, 40], [1, 0.85, 0.8]) is None
    for a in [0 * t, t[::-1], t[:40]]:
        with pytest.raises(ValueError):
            bench.measure(a, np.sin(x), np.cos(x), 20)


def test_public_and_new_inputs_are_disjoint():
    a, _, _ = matrix("public", "back", DEV)
    b, _, _ = matrix("independent", "round", DEV)
    for k, n in [("trials", 33), ("probes", 236), ("corners", 128), ("repeat", 2)]:
        assert len(a[k]) == len(b[k]) == n
        assert not {r["seed"] for r in a[k]} & {r["seed"] for r in b[k]}
        assert [dict(x, seed=0) for x in a[k]] == [dict(x, seed=0) for x in b[k]]


def test_trip_on_plate_slip_even_with_correct_encoder():
    a = matrix("development", "back", DEV)[0]
    r, f, _ = fixture("back", next(x for x in a["shift"] if x.get("slip")))
    g = r["operations"][-1]["guard"]
    assert g["verdict"] == "datum" and abs(g["x_mm"] - TARGET) < 0.05
    assert not r["checks"] and not f[-1][:, 21].any()
    g["stamp"] += 32
    assert "encoder" in check(r, f)


def test_propagate_loaded_slip_without_reset():
    c = Cell("ep15", geometry(DEV, "ep15"), "back", [13, 67], accumulate=True)
    for op in ["place", "open", "close"]:
        for _ in c.run(op, frames=[]):
            pass
        assert c.last["reason"] == "ok"
    expected = c.meter.integral * model.AGE["mm_per_Nmm"]
    saved = (c.d.qpos.copy(), c.d.qvel.copy(), c.d.act.copy(), c.d.time)
    c.age_block()
    assert c.wear == expected > 0 and c.meter.integral == 0
    for a, b in zip(saved, (c.d.qpos, c.d.qvel, c.d.act, c.d.time), strict=True):
        assert np.array_equal(a, b)


@pytest.mark.parametrize("kind", ["ep15", "pcr200"])
def test_stop_and_slide_are_in_different_weld_groups(kind):
    a = matrix("development", "back", DEV)[0]
    p = next(x for x in a["probes"] if x["fault"] == "jam" and x["kind"] == kind)
    r, tracks, _ = fixture("back", p)
    assert len(tracks) == 1 and not r["checks"]
    assert set(r["operations"][0]["unexpected"].split("/")) == {"railStop", "spine"}
    c = Cell(kind, geometry(DEV, kind), "back", pose=(0.03, -0.01, 0.01, 0.03))
    assert np.array_equal(c.d.mocap_pos[0], c.d.mocap_pos[1])
    assert np.array_equal(c.d.mocap_quat[0], c.d.mocap_quat[1])
    assert c.m.body("sleeve").parentid[0] != c.m.body("datum").id
