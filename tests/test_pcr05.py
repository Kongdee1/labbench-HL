"""V5 isolated dry mechanics. Use development inputs only."""

from math import pi
import numpy as np
import pytest
from experiments.pcr.v4 import model as prior
from experiments.pcr.v5 import study, model, bench, utility
from experiments.pcr.v5.cell import Cell
from experiments.pcr.v5.feedback import Feedback
from experiments.pcr.v5.strength import equivalent, margins
from experiments.pcr.v5.audit import check


def test_sample_hold_delay_and_stale():
    g = Feedback("dev", noise=0)
    for i in range(23):
        g.advance(1, 10 if i < 8 else 1)
        assert not g.fresh()
    g.advance(1, 1)
    assert (g.value, g.stamp) == (10, 8)
    for i in range(8):
        assert g.limit(0.01, 1000) == 0.01
        g.advance(1, 1)
    assert g.limit(0.01, 1000) == 0.02
    assert (g.trip, g.reading) == (32, 16)
    for i in range(70):
        g.advance(1, 0, True)
    with pytest.raises(ValueError, match="stale"):
        g.limit(0, 1000)


def test_moment_and_screen():
    r = 0.78
    assert equivalent(
        0, 0, 120, 0, pi * r * r, pi * r**3 / 4, pi * r**3 / 2, 4 / 3
    ) == pytest.approx(1.4 * 4 * 120 / (pi * r**3))
    assert margins(0)["strength_ok"]
    assert not margins(800)["strength_ok"]
    assert margins(373)["strength_ok"] and not margins(373)["fatigue_ok"]


@pytest.mark.parametrize("kind", ["ep15", "pcr200"])
@pytest.mark.parametrize("variant", model.VARIANTS)
def test_limits_change_real_bodies_and_no_new_drives(kind, variant):
    args = kind, (1, 2), (0.0, 0.0), variant
    ref = prior.cell_model(*args)
    a, b = [
        model.cell_model(*args, fit=model.fit_for(label))
        for label in ["tight", "loose"]
    ]
    assert a.nu == b.nu == ref.nu
    assert a.neq == ref.neq
    assert [a.actuator(i).name for i in range(a.nu)] == [
        ref.actuator(i).name for i in range(ref.nu)
    ]
    assert a.geom("foot0").id >= 0 and a.geom("foot1").id >= 0
    assert a.geom("beak").size[0] > b.geom("beak").size[0]
    assert a.geom("rim").size[1] > b.geom("rim").size[1]
    assert a.geom("keeper0").pos[2] < b.geom("keeper0").pos[2]
    assert a.geom("cheek1").size[1] > b.geom("cheek1").size[1]
    assert a.body("sleeve").pos[1] > b.body("sleeve").pos[1]
    assert a.joint("bend").stiffness[0] > b.joint("bend").stiffness[0]
    with pytest.raises(ValueError, match="fit gauge"):
        Cell(kind, study.fixture(91700, kind), variant, fit=model.fit_for("wrong"))


@pytest.mark.parametrize("v", model.VARIANTS)
def test_actual_loaded_closure_and_lag(v):
    r, f, _ = study.probe(
        (v, 91700, "pcr200", "middle", "load", [13, 67], "paired", "nominal", 1)
    )
    assert r["checks"] == [] and r["operations"][-1]["op"] == "return"
    o = r["operations"][2]
    assert o["reason"] == "ok" and o["stress_MPa"] > 0
    assert o["trigger_tick"] >= o["reading_tick"] + 16
    damaged = f.copy()
    damaged[2] = f[2].copy()
    damaged[2][:, 33] = damaged[2][:, 34] + 10
    assert "sensor_clock" in check(r, damaged)
    damaged[2] = f[2].copy()
    damaged[2][:, 36] = o["stress_MPa"] + 1
    assert "stress" in check(r, damaged)
    assert np.isfinite(f[2]).all()


@pytest.mark.parametrize("fault,delay", [("loss", 1), ("lag", 4)])
def test_sensor_loss_stops(fault, delay):
    r, _, _ = study.probe(
        ("back", 91700, "ep15", "middle", fault, [9, 27], "outage", "nominal", delay)
    )
    assert r["checks"] == [] and r["operations"][-1]["reason"] == "stale"


@pytest.mark.parametrize("v", model.VARIANTS)
def test_static_and_missing_lock(v):
    assert bench.compliance(v, 28, "bend")["ok"]
    p, f = bench.pull(v, "ep15", 91700, True)
    assert p["ok"] and f[-1, 2] > 0.15 and p["keeper_N"] == 0.0


@pytest.mark.parametrize("task", utility.TASKS)
def test_utility_uses_same_tip(task):
    for v in model.VARIANTS:
        m, _ = utility.tools(task, v)
        assert m.geom("beak").size[0] * 1000 == pytest.approx(model.radius(v))
        assert utility.run(task, v)[0]["reason"] == "ok"
