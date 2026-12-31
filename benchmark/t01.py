"""Offline T01 rules. Inputs come exclusively from the trusted recorder."""

from dataclasses import dataclass
from math import acos, atan2, degrees, dist, hypot, isfinite, pi, remainder

from labbench.api import Pose
from labbench.task import T01, Evaluation, Task

VERSION = "T01-dev-1"
PERIOD_S = 0.020
MAX_STEPS = 1000
GRASP_INTERVALS = 10
STABLE_INTERVALS = 25
PADS = {"left_pad", "right_pad"}
TOOL = PADS | {"palm"}
NAMES = dict(T01.destinations)


@dataclass(frozen=True, slots=True)
class Sample:
    pose: Pose
    half_width_m: float
    half_height_m: float
    speed_m_s: float
    spin_rad_s: float
    contacts: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Frame:
    time_s: float
    objects: dict[str, Sample]
    # Includes tool/fixture impacts between consecutive control ticks.
    collisions: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Status:
    grasped: bool
    in_slot: bool
    released: bool
    released_over_target: bool
    stable_s: float
    tilt_deg: float
    yaw_error_deg: float | None


@dataclass(frozen=True, slots=True)
class Score(Evaluation):
    objects: dict[str, Status]
    steps: int
    collision_ticks: int
    version: str = VERSION


def geometry(name: str, sample: Sample):
    """World half-extents from the support function of the collision solid."""
    w, x, y, z = sample.pose.quat_wxyz
    if abs(hypot(w, x, y, z) - 1) > 1e-6:
        raise ValueError("Invalid quaternion")
    rows = (
        (1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
        (2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
        (2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)),
    )
    radius, height = sample.half_width_m, sample.half_height_m
    tilt = degrees(acos(max(-1, min(1, rows[2][2]))))
    yaw = None
    if name == "block":
        yaw = abs(degrees(remainder(atan2(rows[1][0], rows[0][0]), pi / 2)))
    extents = tuple(
        height * abs(c) + radius * (hypot(a, b) if yaw is None else abs(a) + abs(b))
        for a, b, c in rows
    )
    return extents, tilt, yaw


def validate(frame, index, initial):
    if (
        not isfinite(frame.time_s)
        or abs(frame.time_s - index * PERIOD_S) > 1e-8
        or frame.objects.keys() != NAMES.keys()
    ):
        raise ValueError("Missing object or discontinuous control clock")
    for name, s in frame.objects.items():
        ref = initial.objects[name]
        if (
            not all(
                map(
                    isfinite,
                    (
                        *s.pose.xyz_m,
                        *s.pose.quat_wxyz,
                        s.half_width_m,
                        s.half_height_m,
                        s.speed_m_s,
                        s.spin_rad_s,
                    ),
                )
            )
            or min(s.half_width_m, s.half_height_m) <= 0
            or min(s.speed_m_s, s.spin_rad_s) < 0
            or (s.half_width_m, s.half_height_m)
            != (ref.half_width_m, ref.half_height_m)
        ):
            raise ValueError("Invalid or inconsistent body sample")


class T01Evaluator:
    def evaluate(
        self, task: Task, trajectory: tuple[Frame, ...], *, abort: str | None = None
    ) -> Score:
        if task != T01 or not trajectory:
            raise ValueError("Expected a nonempty T01 trace from reset")
        steps = len(trajectory) - 1
        violations = set()
        if abort is not None:
            violations.add(abort)
        if steps > MAX_STEPS:
            violations.add("timeout")
        held = dict.fromkeys(NAMES, 0)
        grasped = dict.fromkeys(NAMES, False)
        carrying = dict.fromkeys(NAMES, False)
        deposited = dict.fromkeys(NAMES, False)
        stable = dict.fromkeys(NAMES, 0)
        errors, status = {}, {}
        collision_ticks = 0
        for i, frame in enumerate(trajectory):
            validate(frame, i, trajectory[0])
            if frame.collisions:
                collision_ticks += 1
                violations.update(frame.collisions)
            for name, (gx, gy, gz) in task.destinations:
                s = frame.objects[name]
                (rx, ry, rz), tilt, yaw = geometry(name, s)
                x, y, z = s.pose.xyz_m
                bottom = z - rz
                if abs(x) + rx > 0.35 or abs(y) + ry > 0.25 or bottom < -0.002:
                    violations.add(f"{name}:out_of_bounds")

                contacts = set(s.contacts)
                lifting = contacts == PADS and bottom >= 0.050
                held[name] = held[name] + 1 if lifting else 0
                if held[name] > GRASP_INTERVALS:
                    grasped[name] = carrying[name] = True
                    deposited[name] = False
                released = grasped[name] and contacts.isdisjoint(TOOL)
                errors[name] = dist((x, y, z), (gx, gy, gz + s.half_height_m))
                over = abs(x - gx) + rx <= 0.046 and abs(y - gy) + ry <= 0.046
                # A dropped object cannot subsequently be pushed in for credit.
                if carrying[name] and released:
                    carrying[name] = False
                    deposited[name] = over
                if not over:
                    deposited[name] = False
                inside = (
                    f"{name}_floor" in contacts
                    and over
                    and hypot(x - gx, y - gy) <= 0.020
                    and abs(bottom - gz) <= 0.001
                    and tilt <= 5
                    and (yaw is None or yaw <= 20)
                )
                resting = (
                    released
                    and deposited[name]
                    and inside
                    and s.speed_m_s <= 0.002
                    and s.spin_rad_s <= 0.05
                )
                stable[name] = stable[name] + 1 if resting else 0
                status[name] = Status(
                    grasped[name],
                    inside,
                    released,
                    deposited[name],
                    max(0, stable[name] - 1) * PERIOD_S,
                    tilt,
                    yaw,
                )
        complete = all(n > STABLE_INTERVALS for n in stable.values())
        if not complete and steps == MAX_STEPS:
            violations.add("timeout")
        return Score(
            complete and not violations,
            errors,
            tuple(sorted(violations)),
            status,
            steps,
            collision_ticks,
        )
