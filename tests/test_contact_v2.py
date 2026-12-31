import numpy as np
import pytest
from experiments.contact.v2.fixtures import Assembly, DockV2, GripV2
from experiments.contact.v2.run import scenes
from labbench.api import Action


def test_factor_pairs():
    _, cases = scenes("dock", "dev", 8)
    assert cases[0][0] == cases[-8][0]
    a = Assembly.sample(5, "combined")
    for name, key in [("fit", "hole_x"), ("angle", "roll"), ("sensor", "delay")]:
        assert getattr(a, key) == getattr(Assembly.sample(5, name), key)
    assert a.chamfer > 0 and Assembly.sample(5, "square").chamfer == 0
    _, cases = scenes("grip", "dev", 8)
    assert len(set(i for i, g in cases)) == 44


def test_noisy_observation_never_reaches_judge():
    with DockV2(11, "stress") as d:
        x = d.apply(Action(z=0.08))
        assert x.joints_m[2] == pytest.approx(0.1, abs=0.0003)
        assert x.joints_m[2] != d.trace[-1][7]
        assert d.trace[-1][7] == d.observe().joints_m[2]
        assert all(v * 16 == round(v * 16) for v in x.forces_n)
    with DockV2(11, "stress") as d:
        assert x == d.apply(Action(z=0.08))


def test_rotated_bore_and_tolerance():
    with DockV2(22, "combined") as d:
        a = d.assembly
        assert d._data.body("socket").xmat[8] < 1
        assert d._model.geom("side_x1").pos[0] == pytest.approx(0.008 + a.hole_x / 2000)
        t = np.array([a.x - a.tip_x, a.y - a.tip_y, 11.0]) / 1000
        depth, error, clearance, _ = d.geometry(t)
        assert depth > 0.020 and error < 0.001 and clearance > 0
        assert d.geometry(t + [0.002, 0, 0])[2] < 0


def test_camera_dropout_and_no_repeated_reads():
    with GripV2(21, "blind") as g:
        assert g.photo() is None and g.photo() is None
        with pytest.raises(ValueError):
            g.photo()
    with GripV2(21, "blackout") as g:
        assert g.photo() is None
        for _ in range(20):
            g.apply(Action())
        assert g.photo() is None and not g.finished()


@pytest.mark.parametrize("seed", [9636149061, 9237472916])
def test_archived_slips(seed):
    from experiments.contact.v2.run import source, sandbox, trial
    from experiments.contact.engine import BlindFirst, episode

    with BlindFirst(seed, "edge") as old, sandbox(source("grip", "v1")) as channel:
        episode(old, channel)
        assert old.fault == "drop"
    with GripV2(seed, "blind") as cell, sandbox(source("grip", "v2")) as channel:
        row, _ = trial(cell, channel)
        assert row["success"] and cell.streak >= 51 and not cell.fault


def test_deep_but_side_loaded_probe_requires_correction():
    from experiments.contact.v2.run import source, sandbox, trial

    with (
        DockV2(35384133130, "reference") as cell,
        sandbox(source("dock", "v2")) as channel,
    ):
        row, _ = trial(cell, channel)
        assert row["success"] and row["blocked"] and cell.tries > 4
        assert cell.lowest >= 0.010 and not cell.in_contact


def test_new_probe_cannot_inherit_previous_dwell():
    with DockV2(22, "combined") as cell:
        a = cell.assembly
        x, y = (a.x - a.tip_x) / 1000, (a.y - a.tip_y) / 1000
        for z, n in [(0.039, 52), (0.011, 45), (0.052, 30)]:
            for _ in range(n):
                cell.apply(Action(x, y, z))
        assert cell.result()["success"]
        for z in [0.031, 0.052]:
            for _ in range(24):
                cell.apply(Action(x, y, z))
        assert not cell.fault and not cell.finished() and cell.errors is None


def test_two_missed_frames_do_not_authorize_lift():
    from experiments.contact.v2.run import source, sandbox, trial

    with GripV2(21, "blackout") as cell, sandbox(source("grip", "v2")) as channel:
        row, _ = trial(cell, channel)
        assert row["reason"] == "incomplete" and row["frames"] == [None, None]
        assert not row["raised"] and row["attempts"] == 0
