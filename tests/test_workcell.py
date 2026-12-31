"""Infrastructure diagnostics only. These tests can inspect privileged physics state."""

from dataclasses import fields, replace

import glfw
import numpy as np
import pytest

from labbench.api import Action, Sensors
from labbench.sim import Workcell
from labbench.viewer import jog


@pytest.fixture
def cell():
    with Workcell(rgb=False) as env:
        env.reset(seed=42)
        yield env


def advance(cell, target, steps):
    for _ in range(steps):
        obs = cell.step(target)
    return obs


def contacts(cell):
    return {
        frozenset(cell._model.geom(idx).name for idx in c.geom)
        for c in cell._data.contact
    }


def test_repeatable_rollout_and_restart(cell):
    initial = cell.oracle()
    target = Action(0.1, -0.1, 0.08, 0.04)
    advance(cell, target, 30)
    end = cell.oracle()
    cell.restart()
    assert cell.oracle() == initial
    cell.reset(seed=43)
    assert cell.oracle().objects != initial.objects
    cell.reset(seed=42)
    assert cell.oracle() == initial
    advance(cell, target, 30)
    assert cell.oracle() == end


def test_limited_servo_motion(cell):
    target = Action(0.08, -0.10, 0.04, 0.03)
    first = cell.step(target)
    assert first.time_s == pytest.approx(0.02)
    assert 0 < first.joints_m[0] < 0.0041
    assert first.joints_m[0] != cell._data.ctrl[0]
    last = advance(cell, target, 50)
    assert last.joints_m == pytest.approx((0.08, -0.1, 0.04, 0.015, 0.015), abs=0.0001)


@pytest.mark.parametrize(
    "field,value",
    [
        ("x", 0.231),
        ("y", -0.161),
        ("z", 0.001),
        ("gap", 0.073),
        ("gap", -0.02),
        ("x", np.nan),
        ("z", np.inf),
    ],
)
def test_invalid_command_does_not_advance(cell, field, value):
    before = cell.oracle()
    with pytest.raises(ValueError):
        cell.step(replace(Action(), **{field: value}))
    assert before == cell.oracle()


def test_sensor_contract_and_rgb():
    with Workcell() as env:
        obs = env.reset(seed=3)
        assert type(obs) is Sensors
        assert {f.name for f in fields(obs)} == {
            "time_s",
            "joints_m",
            "forces_n",
            "rgb",
        }
        assert obs.rgb.shape == (480, 640, 3)
        assert obs.rgb.dtype == np.uint8 and obs.rgb.std() > 15
        original = obs.rgb.copy()
        obs.rgb[:] = 0
        np.testing.assert_array_equal(original, env.observe().rgb)
        assert not np.array_equal(original, env.step(Action(0.1)).rgb)
        np.testing.assert_array_equal(original, env.reset(seed=3).rgb)
    with pytest.raises(RuntimeError):
        env.step(Action())


@pytest.mark.parametrize("seed", [0, 17, 42, 101])
def test_free_fall_and_support(cell, seed):
    cell.reset(seed=seed)
    initial = cell.oracle().objects
    cell.step(Action())
    falling = cell.oracle().objects
    advance(cell, Action(), 24)
    for name, pose in cell.oracle().objects.items():
        assert initial[name].xyz_m[2] > falling[name].xyz_m[2] > pose.xyz_m[2]
        assert initial[name].xyz_m[2] - pose.xyz_m[2] == pytest.approx(
            0.012, abs=0.0002
        )
        assert {"table", f"{name}_shell"} in contacts(cell)


def test_vial_lift_and_release_by_contact(cell):
    # Oracle-only fixture alignment. No rack destination, policy or task score.
    advance(cell, Action(), 20)
    x, y, rest = cell.oracle().objects["vial"].xyz_m
    advance(cell, Action(x, y), 65)
    advance(cell, Action(x, y, 0.006), 50)
    grip = Action(x, y, 0.006, 0.020)
    advance(cell, grip, 32)
    lifted = advance(cell, replace(grip, z=0.065), 35)
    for pad in ("left_pad", "right_pad"):
        assert {pad, "vial_shell"} in contacts(cell)
    assert sum(lifted.joints_m[3:]) > grip.gap
    assert {"table", "vial_shell"} not in contacts(cell)
    assert cell.oracle().objects["vial"].xyz_m[2] > rest + 0.05
    advance(cell, Action(x, y, 0.065), 35)
    assert {"table", "vial_shell"} in contacts(cell)
    assert cell.oracle().objects["vial"].xyz_m[2] == pytest.approx(rest, abs=0.0002)


def test_keyboard_stays_within_travel(cell):
    keys = {glfw.KEY_D, glfw.KEY_S, glfw.KEY_Q, glfw.KEY_J}
    target = jog(Action(), keys.__contains__, 5.0)
    assert target == Action(0.23, -0.16, 0.002, 0.002)
    cell.step(target)
