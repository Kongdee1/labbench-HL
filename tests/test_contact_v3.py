"""Mechanical regressions for the dry, versioned contact cell."""

import json
import mujoco as mj
import numpy as np
import pytest

from experiments.contact.v3.model import (
    A,
    G,
    W,
    D,
    PARTS,
    HERE,
    make,
    profile,
    variation,
    tube_profile,
)
from experiments.contact.v3.motion import trajectory
from experiments.contact.v3.bench import trial
from experiments.contact.v3.run import pin, summary


@pytest.mark.parametrize("name", PARTS)
def test_free_object_and_dimensions(name):
    m = make(name, variation(0))
    p = profile(name)
    assert m.joint("item_free").type[0] == mj.mjtJoint.mjJNT_FREE
    assert m.neq == 1 and m.eq_type[0] == mj.mjtEq.mjEQ_JOINT
    assert m.body("item").mass[0] * 1000 == pytest.approx(p["mass"])
    assert m.geom("palm").size * 2000 == pytest.approx(G["size"])
    assert m.geom("mini45").size * 2000 == pytest.approx(
        [W["diameter"], W["height"], 0]
    )
    if "grid" in p:
        assert m.geom("skirt").size[:2] * 2000 == pytest.approx([85.48, 127.76])
        assert m.geom("plate").size[0] * 2000 == pytest.approx(81.5)
        assert m.geom("well_0_1").contype[0] == 0
        assert (
            m.geom("well_0_1").pos[1] - m.geom("well_0_0").pos[1]
        ) * 1000 == pytest.approx(p["pitch"])
        assert sum(
            m.geom(i).name.startswith("well_") for i in range(m.ngeom)
        ) == np.prod(p["grid"])
    else:
        assert m.geom("barrel").size[0] * 2000 == pytest.approx(p["diameter"])
        cap = m.geom("cap")
        assert (cap.pos[2] + cap.size[1]) * 1000 == pytest.approx(p["height"])
        assert m.geom("tip").type[0] == mj.mjtGeom.mjGEOM_MESH
    assert m.sensor("wrist_force").type[0] == mj.mjtSensor.mjSENS_FORCE
    assert m.sensor("wrist_torque").type[0] == mj.mjtSensor.mjSENS_TORQUE
    assert (
        m.body_subtreemass[m.body("flange").id] * 1000 + p["mass"] * 1.3 < A["payload"]
    )
    assert D["finger_mass"] <= G["max_finger_mass"]
    assert D["finger_length"] <= G["max_finger_length"]
    assert p["mass"] * 1.3 < G["friction_payload"]


def test_different_tube_bases_and_nominal_motion():
    assert tube_profile(profile("ep15")) != tube_profile(profile("ep20"))
    for name in PARTS:
        a, b = [
            np.asarray([row for _, row in trajectory(name, dt)])
            for dt in (0.001, 0.0005)
        ]
        np.testing.assert_allclose(a, b[1::2], atol=1e-12)
        assert np.max(b[:, 2]) * 1000 < A["travel"][2]
        assert np.max(b[:, 3]) * 2000 <= G["stroke"]
        assert np.max(abs(np.diff(b[:, 2]))) * 2e6 <= A["max_z_speed"]
        assert np.max(abs(np.diff(b[:, 3]))) * 2e6 <= G["max_finger_speed"]


def test_bracket_error_changes_physics_not_commands():
    a, b = make("c15", variation(0)), make("c15", variation(5))
    assert not np.allclose(a.body("target").quat, b.body("target").quat)
    assert a.geom("barrel").size[0] != b.geom("barrel").size[0]
    assert a.geom("left_pad").friction[0] != b.geom("left_pad").friction[0]
    assert a.body("item").mass[0] != b.body("item").mass[0]
    assert variation(5) == variation(5)


def test_nominal_physics_retains_small_tube():
    r = trial("ep15", 0)
    assert r["picked"] and r["seated"] and r["settled_s"] >= 0.4
    assert r["max_pad_overlap_mm"] < 0.1
    assert r["max_z_mm_s"] <= A["max_z_speed"]


def test_frozen_archive_matches_inputs():
    folder = HERE / "sensitivity"
    manifest = json.loads((folder / "manifest.json").read_text())
    assert pin() == manifest["inputs"] == json.loads((HERE / "freeze.json").read_text())
    rows = [json.loads(s) for s in (folder / "rows.jsonl").read_text().splitlines()]
    assert [[r["name"], r["seed"], r["step_ms"] / 1000] for r in rows] == manifest[
        "cases"
    ]
    assert summary(rows) == json.loads((folder / "summary.json").read_text())


def test_quarter_millisecond_contact_regression():
    from experiments.contact.v3.check import warnings
    from experiments.contact.v3.compare import archive, compare
    from experiments.contact.v3.contact_check import inspect

    assert len(list(compare())) == 18
    affected = next(
        r
        for r in archive("sensitivity")
        if r["name"] == "ep15" and r["seed"] == 1947679826 and r["step_ms"] == 1
    )
    assert "inspect_contact_overlap" in warnings(affected)
    assert affected["seated"] == 1
    assert not any(warnings(row) for row in archive("quarter"))
    detail = inspect(0.00025)["worst_right_pad"]
    assert detail["solver_mm"] <= detail["projected_x_mm"] + 0.001
    assert 0 < detail["solver_mm"] < 0.1
