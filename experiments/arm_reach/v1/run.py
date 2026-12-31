"""Offline layout screening. No motion commands, sensor policies or benchmark scores."""

import hashlib
import json
from math import ceil
import platform
import subprocess
import numpy as np
from .kinematics import (
    CELL,
    CONFIG,
    SHARED,
    ARM,
    SPEC,
    BENCH,
    TOOL,
    LENGTH,
    D,
    HERE,
    DOWN,
    SIDE,
    inverse,
    forward,
)

LAYOUT = CELL["layout"]


def route(case):
    pitch, rail = case["pitch_mm"], case["rail_half_mm"]
    if not (
        0 <= rail < pitch and 2 * rail <= CELL["optional_rail"]["max_catalog_stroke_mm"]
    ):
        raise ValueError("invalid rail travel")
    stations = dict(zip(LAYOUT["stations"], (-1, 0, 1), strict=True))
    z = LAYOUT["station_z_mm"]
    high = LAYOUT["high_transfer_z_mm" if case["high"] else "low_transfer_z_mm"]
    y = LAYOUT["station_y_mm"]
    prev = None
    for name in LAYOUT["visit"]:
        i = stations[name]
        if prev is not None and rail:
            yield "slide", [pitch * prev + rail * (i - prev), y, high, rail * i]
        yield "above_" + name, [pitch * i, y, high, rail * i]
        yield "seat_" + name, [pitch * i, y, z, rail * i]
        yield "lift_" + name, [pitch * i, y, high, rail * i]
        prev = i


def samples(waypoints):
    prev = None
    for name, target in waypoints:
        target = np.asarray(target, float)
        if not np.isfinite(target).all():
            raise ValueError("invalid station")
        if prev is None:
            yield name, target
        else:
            count = max(
                1,
                ceil(
                    max(np.linalg.norm(target[:3] - prev[:3]), abs(target[3] - prev[3]))
                    / D["step_mm"]
                ),
            )
            for i in range(1, count + 1):
                yield name, prev + (target - prev) * i / count
        prev = target


def obstructed(p):
    x, y, z, w, d, h = LAYOUT["obstacle_xyz_size_mm"]
    r = D["tool_xy_margin_mm"]
    return bool(
        abs(p[0] - x) <= w / 2 + r
        and abs(p[1] - y) <= d / 2 + r
        and p[2] - D["box_extent_below_tip_mm"] - D["tool_z_margin_mm"] <= z + h
        and p[2] + LENGTH + D["tool_z_margin_mm"] >= z
    )


def save_frames(frames, states, path):
    """Keep drawing points only. The viewer cannot replay these as joint commands."""
    if frames is None or not states:
        return
    history = min(states, key=lambda row: row[1])[-1]
    for (phase, p), q in zip(samples(path), history):
        points, _ = forward(q)
        points += [p[3], 0, LAYOUT["base_z_mm"]]
        frames.append([phase, points.round(3).tolist()])


def screen(path, rotation, obstacle=False, frames=None):
    path = list(path)
    states = []
    limit = np.radians(SPEC["joint_limit_abs_deg"])
    for index, (phase, p) in enumerate(samples(path)):
        if obstacle and obstructed(p):
            save_frames(frames, states, path)
            return dict(
                status="tool_obstacle", phase=phase, sample=index, xyz_mm=p[:3].tolist()
            )
        target = p[:3] - [p[3], 0, LAYOUT["base_z_mm"]]
        options = list(inverse(target, rotation))
        candidates = []
        for q in options:
            if not index:
                candidates.append((q, 0.0, q.copy(), q.copy(), [q]))
                continue
            for last, peak, low, high, history in states:
                delta = (q - last + np.pi) % (2 * np.pi) - np.pi
                new = last + delta
                jump = float(np.degrees(abs(delta).max()))
                if jump <= D["max_sample_joint_delta_deg"] and np.all(
                    abs(new) <= limit
                ):
                    candidates.append(
                        (
                            new,
                            max(peak, jump),
                            np.minimum(new, low),
                            np.maximum(new, high),
                            history + [new],
                        )
                    )
        if not candidates:
            save_frames(frames, states, path)
            return dict(
                status="no_continuity" if options else "no_pose",
                phase=phase,
                sample=index,
                xyz_mm=p[:3].tolist(),
            )
        states = candidates
    if not states:
        raise ValueError("empty route")
    save_frames(frames, states, path)
    _, peak, low, high, _ = min(states, key=lambda row: row[1])
    return dict(
        status="sampled",
        samples=index + 1,
        waypoints=len(path),
        max_jump_deg=round(peak, 4),
        min_deg=np.degrees(low).round(3).tolist(),
        max_deg=np.degrees(high).round(3).tolist(),
    )


def gantry(path):
    xyz = np.array([p[:3] for _, p in path])
    span = np.ptp(xyz, axis=0)
    budget = np.array(BENCH["gantry"]["travel_mm"])
    return dict(xyz_span_mm=span.tolist(), within_travel=bool(np.all(span <= budget)))


def report(traces=None):
    if CELL["simulation_only"] is not True or BENCH["simulation_only"] is not True:
        raise ValueError("simulation only")

    def trace(name):
        if traces is not None:
            traces[name] = []
            return traces[name]

    cases = {}
    for name, case in CELL["cases"].items():
        path = list(route(case))
        cases[name] = dict(
            arm=screen(path, DOWN, case["obstacle"], trace(name)), gantry=gantry(path)
        )
    a, b = LAYOUT["side_entry_mm"]
    side = screen(
        [("standby", [*a, 0]), ("enter", [*b, 0]), ("withdraw", [*a, 0])],
        SIDE,
        frames=trace("side"),
    )
    return dict(
        stage="development",
        commit=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=HERE, text=True
        ).strip(),
        python=platform.python_version(),
        numpy=np.__version__,
        seed=None,
        sha256={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (CONFIG, ARM, SHARED, HERE / "kinematics.py", HERE / "run.py")
        },
        tool_length_mm=LENGTH,
        moving_load_g=TOOL["mass_g"]
        + 2 * TOOL["finger_g"]
        + D["adapter_g"]
        + D["empty_box_g"],
        cases=cases,
        side=side,
    )


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, allow_nan=False))
