"""Six-axis motion compiler. Interpolate the tool pose, then select continuous inverse branches."""

from functools import lru_cache
import math
import numpy as np
from experiments.arm_reach.v1.kinematics import DOWN, SIDE, inverse, SPEC, D
from .policy import plan, duration


def orientation(task, angle):
    a = math.radians(angle)
    if task in ("door", "lid"):
        a = -a
    c, s = math.cos(a), math.sin(a)
    if task == "lid":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]]) @ SIDE
    if task == "invert":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]) @ SIDE
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ (
        DOWN if task in ("cross", "change", "screw") else SIDE
    )


@lru_cache(maxsize=8000)
def solutions(task, tip, angle):
    return tuple(inverse(tip, orientation(task, angle)))


@lru_cache(maxsize=32)
def compile_path(task, baseline=False):
    actions = plan(task, baseline)
    paths = []
    limits = np.radians(SPEC["joint_limit_abs_deg"])
    speeds = np.radians(SPEC["joint_speed_max_deg_s"])
    stops = []
    durations = []
    for i, b in enumerate(actions):
        a = actions[max(i - 1, 0)]
        steps = max(
            1,
            math.ceil(math.dist(a.tip, b.tip) / 6),
            math.ceil(abs(a.angle - b.angle) / 2),
        )
        start = len(durations)
        for j in range(1, steps + 1):
            tip = tuple(x + (y - x) * j / steps for x, y in zip(a.tip, b.tip))
            angle = a.angle + (b.angle - a.angle) * j / steps
            candidates = []
            for q in solutions(task, tip, angle):
                if not durations:
                    candidates.append((q, 0.0, [q]))
                    continue
                for last, cost, hist in paths:
                    delta = (q - last + np.pi) % (2 * np.pi) - np.pi
                    if max(abs(delta)) > np.radians(
                        D["max_sample_joint_delta_deg"]
                    ) or np.any(abs(last + delta) > limits):
                        continue
                    candidates.append(
                        (
                            last + delta,
                            cost + max(abs(delta) / speeds),
                            hist + [last + delta],
                        )
                    )
            if not candidates:
                raise ValueError(f"no continuous branch at {b.label} {tip} {angle}")
            paths = candidates
            durations.append(duration(a, b, baseline) / steps)
        stops.append((start, len(durations)))
    # Prefer wrist above the handle on the door swing, leaving space for the palm.
    if task == "door" and not baseline:
        paths = sorted(paths, key=lambda item: item[0][4] < 0)
        paths = [item for item in paths if item[0][4] > 0 and item[0][0] < 0] or paths
    q = np.array(min(paths, key=lambda item: item[1])[2])
    times = np.maximum(
        durations, np.max(abs(np.diff(q, axis=0, prepend=q[:1])) / speeds, axis=1)
    )
    return actions, stops, q, times


def segments(task, baseline, dt):
    moves, indices, q, t = compile_path(task, baseline)
    for i, (start, end) in enumerate(indices):
        b = moves[i]
        a = moves[max(i - 1, 0)]
        # One quintic time law per uninterrupted sweep, also for a curved door path.
        if i and a.label == "operate" and not a.event:
            continue
        k = i
        while moves[k].label == "operate" and not moves[k].event:
            k += 1
        b = moves[k]
        end = indices[k][1]
        total = (end - start) * max(t[start:end])
        ticks = max(1, math.ceil(1.876 * total / dt))
        u = np.arange(ticks + 1) / ticks
        f = u**3 * (10 - 15 * u + 6 * u**2)
        pos = np.linspace(0, 1, end - start + 1)
        joints = np.vstack((q[max(0, start - 1)], q[start:end]))
        refs = np.column_stack([np.interp(f, pos, v) for v in joints.T])
        gap = (a.gap + (b.gap - a.gap) * f) / 2000
        hold = 0.5 if b.event in ("rest", "parked", "closed") else 0.18
        yield b, refs, gap, round(hold / dt)
