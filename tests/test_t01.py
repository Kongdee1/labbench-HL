"""Synthetic trusted replay fixtures and a physical contact adapter test."""

from dataclasses import replace
from math import cos, radians, sin

import pytest

from benchmark.record import RecordedCell
from benchmark.t01 import Frame, MAX_STEPS, Sample, T01Evaluator
from labbench.api import Action, Pose
from labbench.task import T01


def replay(lift=11, rest=26):
    frames = []
    for i in range(1 + lift + rest):
        objects = {}
        for name, (x, y, z) in T01.destinations:
            if i == 0:
                pos, contacts = (-0.12, y, 0.025), ("table",)
            elif i <= lift:
                pos, contacts = (x, y, 0.080), ("left_pad", "right_pad")
            else:
                pos, contacts = (x, y, z + 0.025), (name + "_floor",)
            objects[name] = Sample(
                Pose(pos, (1, 0, 0, 0)), 0.020, 0.025, 0.0, 0.0, contacts
            )
        frames.append(Frame(i * 0.02, objects))
    return frames


def score(frames):
    return T01Evaluator().evaluate(T01, tuple(frames))


def edit(frame, name="vial", **changes):
    frame.objects[name] = replace(frame.objects[name], **changes)


def test_exact_minimum_both_simultaneously():
    result = score(replay())
    assert result.success and result.objects["vial"].stable_s == 0.5
    assert not score(replay(lift=10)).objects["block"].grasped
    assert not score(replay(rest=25)).success
    assert not score(replay(lift=0)).success


@pytest.mark.parametrize(
    "contacts", [("left_pad",), ("right_pad",), ("left_pad", "right_pad", "table"), ()]
)
def test_real_grasp_required(contacts):
    frames = replay()
    edit(frames[5], contacts=contacts)
    assert not score(frames).objects["vial"].grasped


def test_too_low_and_no_contact_after_flyby():
    frames = replay()
    edit(frames[1], pose=Pose((0.17, -0.075, 0.074), (1, 0, 0, 0)))
    assert not score(frames).success
    frames = replay(rest=40)
    edit(frames[-1], contacts=())
    assert not score(frames).success


@pytest.mark.parametrize(
    "changes",
    [
        dict(contacts=("block_floor",)),
        dict(contacts=("vial_floor", "left_pad")),
        dict(contacts=("vial_floor", "palm")),
        dict(speed_m_s=0.0021),
        dict(spin_rad_s=0.051),
        dict(pose=Pose((0.17, 0.075, 0.031), (1, 0, 0, 0))),
        dict(pose=Pose((0.17, -0.075, 0.033), (1, 0, 0, 0))),
        dict(pose=Pose((0.17, -0.075, 0.031), (cos(0.06), sin(0.06), 0, 0))),
    ],
)
def test_wrong_slot_held_unstable_or_misaligned_resets_window(changes):
    frames = replay(rest=45)
    edit(frames[-25], **changes)
    result = score(frames)
    assert not result.success and result.objects["vial"].stable_s <= 0.46


def test_symmetry_and_projected_box_overhang():
    frames = replay()

    def rotate(name, angle, dx=0):
        a = radians(angle / 2)
        edit(
            frames[-1],
            name,
            pose=Pose(
                (0.17 + dx, dict(T01.destinations)[name][1], 0.031),
                (cos(a), 0, 0, sin(a)),
            ),
        )

    rotate("vial", 123)
    rotate("block", 90)
    assert score(frames).success
    rotate("block", 45)
    assert not score(frames).success
    # A slightly tilted, rotated square can project beyond the inner wall.
    a, b = radians(19 / 2), radians(4.9 / 2)
    edit(
        frames[-1],
        "block",
        pose=Pose(
            (0.1899, 0.075, 0.0326),
            (cos(a) * cos(b), -sin(a) * sin(b), cos(a) * sin(b), sin(a) * cos(b)),
        ),
    )
    assert not score(frames).objects["block"].in_slot


def test_persistent_violations_and_time_limit():
    frames = replay()
    edit(frames[0], pose=Pose((0.34, 0.1, 0.025), (1, 0, 0, 0)))
    frames[3] = replace(frames[3], collisions=("collision:left_pad:vial_slot",))
    result = score(frames)
    assert not result.success and result.collision_ticks == 1
    assert "vial:out_of_bounds" in result.violations
    assert score(replay(rest=MAX_STEPS - 11)).success
    assert score(replay(rest=MAX_STEPS - 10)).violations == ("timeout",)
    assert score(replay(lift=0, rest=MAX_STEPS)).violations == ("timeout",)


@pytest.mark.parametrize("invalid", ["clock", "missing", "nan", "size", "rotation"])
def test_reject_corrupt_trace(invalid):
    frames = replay()
    if invalid == "clock":
        del frames[3]
    elif invalid == "missing":
        del frames[-1].objects["block"]
    elif invalid == "nan":
        edit(frames[-1], speed_m_s=float("nan"))
    elif invalid == "size":
        edit(frames[-1], half_width_m=0.002)
    else:
        edit(frames[-1], pose=Pose((0.17, -0.075, 0.031), (0, 0, 0, 0)))
    with pytest.raises(ValueError):
        score(frames)


def test_record_real_lift_and_fixture_impact():
    with RecordedCell(rgb=False) as cell:
        cell.reset(seed=42)
        frames = [cell.frame()]

        def move(action, n):
            for _ in range(n):
                cell.step(action)
                frames.append(cell.frame())

        move(Action(), 20)
        x, y, _ = frames[-1].objects["vial"].pose.xyz_m
        move(Action(x, y), 65)
        move(Action(x, y, 0.006), 50)
        move(Action(x, y, 0.006, 0.020), 32)
        move(Action(x, y, 0.065, 0.020), 45)
        result = score(frames)
        assert result.objects["vial"].grasped and not result.objects["vial"].released
        assert not result.success and not result.violations
        move(Action(x, y, 0.065), 35)
        assert score(frames).objects["vial"].released
        move(Action(0.17, 0.075, 0.1), 110)
        move(Action(0.17, 0.075, 0.002), 55)
        assert score(frames).collision_ticks > 0


def test_drop_then_push_does_not_count_but_regrasp_can_recover():
    frames = replay(rest=40)
    edit(
        frames[12], pose=Pose((-0.1, -0.075, 0.025), (1, 0, 0, 0)), contacts=("table",)
    )
    assert not score(frames).success
    for frame in frames[13:24]:
        edit(
            frame,
            pose=Pose((0.17, -0.075, 0.080), (1, 0, 0, 0)),
            contacts=("left_pad", "right_pad"),
        )
    assert score(frames).success


def test_quiet_window_restarts_after_last_motion():
    frames = replay(rest=40)
    edit(frames[-26], spin_rad_s=0.06)
    assert score(frames).objects["vial"].stable_s == 0.48
    edit(frames[-26], spin_rad_s=0.05)
    assert score(frames).success
