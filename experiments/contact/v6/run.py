"""Deterministic paired development runs. No hardware, no held-out data."""

import csv
import hashlib
from itertools import product
from math import radians, degrees
import json
from random import Random
import platform

from .contact import HERE, DATA, CFG, H, U, OPEN_Z, Cap, rotate, sample
from .control import probe, advance, LOAD_STOP, Follow

AXES = [
    (v if i == 0 else 0.0, v if i == 1 else 0.0, v if i == 2 else 0.0)
    for i in range(3)
    for v in (-0.5, 0.5)
]
CORNERS = list(product([-0.5, 0.5], repeat=3))
ANGLES = (0, 30, 55, 90, 110)


def position(angle, height, offset, outward=0.0):
    r, z = rotate(U + outward, height, angle)
    x, y, dz = offset
    return x, r - y, z + dz


def static_test(angle_deg, closing, offset, feedback, seed, flat=False):
    angle = radians(angle_deg)
    z = 3 if closing else -3 if flat else OPEN_Z
    rng = Random(seed)
    worst = float("inf")

    def read(t):
        nonlocal worst
        tool = position(angle, z + (-t if closing else t), offset)
        f, _, margin, _, _ = sample(tool, angle, closing, flat)
        worst = min(worst, margin)
        return f + rng.uniform(-CFG["noise_force_N"], CFG["noise_force_N"])

    step, _, count = probe(read, feedback)
    f, _, margin, overlap, gap = sample(
        position(angle, z + (-step if closing else step), offset), angle, closing, flat
    )
    if worst <= 0 or overlap <= 0:
        status = "interference"
    elif gap > 1.0e-6:
        status = "separated"
    elif abs(gap) < 1.0e-6:
        status = "tangent"
    elif f > 1.6:
        status = "overload"
    elif f < 0.4:
        status = "underload"
    else:
        status = "seated"
    return dict(
        angle_deg=angle_deg,
        closing=closing,
        offset=offset,
        feedback=feedback,
        status=status,
        travel_mm=step,
        force_N=f,
        guard_mm=worst,
        overlap_mm=overlap,
        original_geometry="separated"
        if gap > 1e-6
        else "penetrating"
        if gap < -1e-6
        else "tangent",
        samples=count,
    )


MODES = ("fixed", "seek", "follow", "register")


def opening(offset, release, rest, tau, mode, seed, trace=None, pixel_error=None):
    assert mode in MODES
    feedback = mode != "fixed"
    rng = Random(seed)
    cap = Cap(release, rest, tau)
    phase = 0.0
    dt = CFG["dt_s"]
    peak = 0.0
    min_guard = float("inf")
    min_overlap = 10.0
    zero_count = 0
    contact_frames = 0
    release_deg = None
    # Side entry is complete. Compare identical hook geometry and load scenarios.
    start = -1.30 if feedback else 0.0
    ctrl = Follow() if mode == "follow" else None
    if mode == "register":
        # Synthetic image of the gap at the nominal approach, before lateral entry.
        _, r, _ = position(0, OPEN_Z + start, offset)
        err = CFG["camera_mm"]
        bias = (
            Random(seed + 10000).uniform(-err, err)
            if pixel_error is None
            else pixel_error
        )
        ctrl = Follow(r + bias)
    for i in range(1400):
        tool = position(phase, OPEN_Z + start, offset, ctrl.outward if ctrl else 0.0)
        if ctrl:
            tool = (tool[0], tool[1] + ctrl.correction, tool[2])
        before = degrees(cap.angle)
        load, guard, overlap = cap.step(tool, dt)
        min_guard = min(min_guard, guard)
        min_overlap = min(min_overlap, overlap)
        peak = max(peak, load)
        if not cap.latched:
            if release_deg is None:
                release_deg = degrees(phase)
            if load < 0.05:
                zero_count += 1
            else:
                contact_frames += 1
        measured = load + rng.uniform(-CFG["noise_force_N"], CFG["noise_force_N"])
        camera = degrees(cap.angle) + rng.uniform(
            -CFG["noise_angle_deg"], CFG["noise_angle_deg"]
        )
        if trace is not None:
            trace.append(
                [
                    round(i * dt, 4),
                    round(degrees(phase), 3),
                    round(before, 3),
                    round(load, 4),
                    round(guard, 4),
                    int(cap.latched),
                    *map(lambda x: round(x, 4), tool),
                ]
            )
        if guard <= 0 or overlap <= 0:
            reason = "interference"
            break
        if max(load, measured) >= LOAD_STOP:
            reason = "load_stop"
            break
        if ctrl:
            reason = ctrl.update(measured, camera)
            if reason:
                break
            start = ctrl.rise
            phase = ctrl.phase
            continue
        if start < 0:
            start = min(0, start + 0.012)
            continue
        phase, reason = advance(phase, measured, camera, feedback)
        if reason:
            break
    else:
        reason = "timeout"
    end = degrees(cap.angle)
    reached = not cap.latched and end >= 109.8 and reason in ("observed", "travel_end")
    # Paired branch: hold the last XYZ position, or remove the load instantaneously.
    free = cap.free_angle(CFG["hold_s"]) if reached else None
    held = None
    hold_peak = 0.0
    hold_margin = None
    if reached:
        hold_margin = float("inf")
        for _ in range(round(CFG["hold_s"] / dt)):
            force, clearance, _ = cap.step(tool, dt)
            hold_margin = min(hold_margin, clearance)
            hold_peak = max(force, hold_peak)
            if force >= LOAD_STOP or clearance <= 0:
                break
        else:
            held = degrees(cap.angle)
    return dict(
        offset=offset,
        release_N=release,
        rest_deg=rest,
        tau_s=tau,
        mode=mode,
        stop=reason,
        peak_N=peak,
        guard_mm=min_guard,
        overlap_mm=min_overlap,
        steps=i + 1,
        unlock_phase_deg=release_deg,
        angle_deg=end,
        reached=reached,
        unloaded_frames=zero_count,
        loaded_frames=contact_frames,
        angle_1s_deg=free,
        held_deg=held,
        hold_peak_N=hold_peak,
        hold_guard_mm=hold_margin,
    )


def write(name, rows):
    with (HERE / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow(
                {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}
            )


def main():
    from collections import Counter

    seed = CFG["seed"]
    report = dict(
        version=DATA["version"],
        seed=seed,
        python=platform.python_version(),
        inputs={},
        opening_z_mm=OPEN_Z,
        hinge_mm=H,
        static={},
        dynamic={},
    )
    for name in (
        "contact.py",
        "control.py",
        "parameters.json",
        "run.py",
        "../v5/blade.step",
        "../v3/sources.json",
    ):
        report["inputs"][name] = hashlib.sha256((HERE / name).read_bytes()).hexdigest()
    static = []
    for name, offsets, flat in [
        ("v5", AXES, True),
        ("hook", AXES, False),
        ("combined", CORNERS, False),
    ]:
        for feedback in (False, True):
            rows = [
                static_test(a, b, o, feedback, seed + i, flat)
                for i, (a, b, o) in enumerate(product(ANGLES, (False, True), offsets))
            ]
            key = name + ("_seek" if feedback else "_fixed")
            report["static"][key] = dict(
                n=len(rows),
                status=dict(Counter(r["status"] for r in rows)),
                geometry=dict(Counter(r["original_geometry"] for r in rows)),
                guard_min_mm=min(r["guard_mm"] for r in rows),
                peak_N=max(r["force_N"] for r in rows),
            )
            static.extend(dict(group=name, **r) for r in rows)
    write("touch.csv", static)
    dynamic = []
    scenarios = list(
        product(
            AXES + CORNERS, CFG["equivalent_release_N"], CFG["rest_deg"], CFG["tau_s"]
        )
    )
    for mode in MODES:
        rows = [opening(*s, mode, seed + i) for i, s in enumerate(scenarios)]
        dynamic.extend(rows)
        good = [r for r in rows if r["reached"]]
        report["dynamic"][mode] = dict(
            held_above_90_deg=sum((r["held_deg"] or 0) >= 90 for r in good),
            held_peak_N=max((r["hold_peak_N"] for r in good), default=None),
            n=len(rows),
            reached=len(good),
            stop=dict(Counter(r["stop"] for r in rows)),
            guard_min_mm=min(r["guard_mm"] for r in rows),
            with_unloaded_frames=sum(r["unloaded_frames"] > 0 for r in good),
            still_above_90_deg=sum(r["angle_1s_deg"] >= 90 for r in good),
            per_load={
                n: sum(r["release_N"] == n for r in good)
                for n in CFG["equivalent_release_N"]
            },
        )
    write("opening.csv", dynamic)
    sensitivity = []
    for error in (-0.30, -0.15, -0.08, 0.08, 0.15, 0.30):
        for i, (o, n) in enumerate(
            product(AXES + CORNERS, CFG["equivalent_release_N"])
        ):
            r = opening(o, n, 75, 0.25, "register", seed + i, pixel_error=error)
            sensitivity.append(dict(camera_bias_mm=error, **r))
    write("sensitivity.csv", sensitivity)
    (HERE / "review.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps([report["static"], report["dynamic"]], indent=1))


if __name__ == "__main__":
    main()
