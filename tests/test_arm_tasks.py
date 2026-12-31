"""Public six-axis fixture checks, independent of the existing gantry benchmarks."""

from collections import Counter
import json
import random

import mujoco as mj
import numpy as np
import pytest

from experiments.arm_reach.v1.kinematics import forward
from experiments.arm_tasks.v1 import path, policy, rig, study
from experiments.arm_tasks.v1.run import HERE, digest, run


def test_frozen_inputs_and_complete_public_runs():
    freeze = json.loads((HERE / "freeze.json").read_text())
    assert freeze["files"] == study.signatures()
    assert freeze["rows"] == digest(HERE / freeze["development"] / "rows.jsonl")
    rng = random.Random(digest(HERE / "freeze.json"))
    seeds = rng.sample(range(1000000, 2000000000), 10)
    for stage, folder, count in [
        ("development", freeze["development"], 54),
        ("validation", "validation", 191),
    ]:
        location = HERE / folder
        meta = json.loads((location / "meta.json").read_text())
        assert meta["stage"] == stage and meta["files"] == freeze["files"]
        assert meta["public_seeds"] == (seeds if stage == "validation" else [])
        rows = study.read_rows(location)
        assert len(rows) == count
        assert Counter(
            (r["task"], r["seed"], r["baseline"], r["dt"], r["fault"]) for r in rows
        ) == Counter(study.jobs(stage, seeds))
        assert study.summary(rows) == json.loads(
            (location / "summary.json").read_text()
        )
        for r in rows:
            if r["baseline"]:
                continue
            assert r["ok"] and r["reason"] == study.FAULTS.get(r["fault"], "ok")
            assert r["peak_finger_N"] <= 6 and r["seconds"] <= 120
            if r["fault"] in {
                "busy",
                "occupied",
                "wrong_item",
                "overload",
                "out_of_reach",
                "estop",
                "stale",
            }:
                assert r["steps"] == 0
            if r["fault"] == "interrupt":
                assert r["seconds"] == 0.4
            if not r["fault"]:
                check_events(r)


def check_events(r):
    task = r["task"]
    events = r["events"]
    rests = [e for e in events if e["event"] == "rest"]
    assert len(rests) == dict(cross=4, side=2, rack=2, invert=1).get(task, 0)
    for e in rests:
        assert e["error_mm"] <= 3 and e["angle_deg"] <= 5 and e["stable_s"] >= 0.30
        assert e["lift_mm"] >= (60 if task == "invert" else 25)
    if task == "change":
        assert [(e["id"], e["event"]) for e in events] == [
            (i, key)
            for i in (0, 1)
            for key in ("lock", "follow", "follow", "unlock", "parked")
        ]
        assert min(e["rise_mm"] for e in events if e["event"] == "follow") >= 50
    limits = dict(drawer=120, door=55, screw=110, lid=90, invert=175)
    if task in limits:
        (extent,) = (e for e in events if e["event"] == "extent")
        assert extent["extent"] >= limits[task]
        if task == "screw":
            assert extent["rise_mm"] >= 1.5 and r["peak_q6_constraint_Nm"] < 0.25
        if task != "invert":
            assert events[-1]["event"] == "closed"
            assert abs(events[-1]["residual"]) <= (2 if task == "drawer" else 3)


@pytest.mark.parametrize("task", policy.TASKS)
def test_continuous_path_flange_matches_robot(task):
    m = rig.build(task, 0, 0.001)
    d = mj.MjData(m)
    last = None
    for move, refs, gap, _ in path.segments(task, False, 0.001):
        if last is not None:
            np.testing.assert_allclose(last, refs[0], atol=1e-8)
        last = refs[-1]
        assert (abs(refs) <= np.radians(path.SPEC["joint_limit_abs_deg"])).all()
        assert (
            abs(np.diff(refs, axis=0)) * 1000
            <= np.radians(path.SPEC["joint_speed_max_deg_s"]) + 1e-8
        ).all()
        assert max(abs(np.diff(gap))) * 1000 <= 0.025001
        d.qpos[:6] = last
        mj.mj_forward(m, d)
        points, rotation = forward(last)
        flange = d.body("flange")
        np.testing.assert_allclose(flange.xpos * 1000, points[-2], atol=1e-6)
        np.testing.assert_allclose(flange.xmat.reshape(3, 3), rotation, atol=1e-7)
        np.testing.assert_allclose(points[-1], move.tip, atol=1e-6)


@pytest.mark.parametrize(
    "task,fault,expected",
    [
        ("change", "lost_lock", "lock_feedback"),
        ("screw", "jam", "torque_stop"),
        ("rack", "slip", "grip_feedback"),
        ("side", "occupied", "interlock"),
    ],
)
def test_live_signal_stop(task, fault, expected):
    result = run(task, fault=fault)
    assert result["reason"] == expected
    assert (result["steps"] == 0) == (fault == "occupied")
    assert not any(e["event"] in ("rest", "parked", "closed") for e in result["events"])


def test_direct_door_loses_contact_but_arc_closes():
    assert run("door", baseline=True)["reason"] == "lost_grip"
    result = run("door")
    assert result["reason"] == "ok"
    check_events(result)
