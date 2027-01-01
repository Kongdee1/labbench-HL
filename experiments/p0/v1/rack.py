"""Bidirectional extension of contact/v3/bench.py. One live free body, two scored legs."""

from dataclasses import replace
from hashlib import sha256
import math
from unittest.mock import patch
import mujoco as mj
import numpy as np
from experiments.contact.v3 import model, motion
from experiments.contact.v3.model import D, W, BASE


def sensors(seed):
    if seed == 0:
        return np.zeros(2), ((0.0, 0.0),) * 3
    rng = np.random.default_rng([seed, 811])
    delta = rng.uniform(-2, 2, 2)
    reads = delta + rng.uniform(-0.06, 0.06, (3, 2))
    reads[rng.integers(3), rng.integers(2)] += rng.choice([-2.5, 2.5])
    return delta, tuple(tuple(map(float, p)) for p in reads)


def cycle(name, seed, register, dt=0.001):
    delta, readings = sensors(seed)
    correction = register(readings)
    result = dict(readings=readings, correction=correction, legs=[], ok=False)
    if (
        correction is None
        or len(correction) != 2
        or not all(math.isfinite(a) and abs(a) <= 2.1 for a in correction)
    ):
        return dict(result, reason="unregistered")
    v = model.variation(seed)
    v = replace(v, target_x=v.target_x + delta[0], target_y=v.target_y + delta[1])
    m = model.make(name, v, dt)
    d = mj.MjData(m)
    m.actuator_biasprm[2, 0] = 9.81 * m.body_subtreemass[m.body("z_slide").id]
    nominal = motion.plan(name)
    for reverse in (False, True):
        plan = []
        for phase, a, hold in nominal:
            x = -a.x if reverse else a.x
            at_device = x > 0
            dx, dy = correction if at_device else (0, 0)
            # Start the return exactly at the preceding retreat setpoint.
            z = a.z + (0.002 if reverse and phase in ("start", "retreat") else 0)
            plan.append((phase, replace(a, x=x + dx / 1000, y=dy / 1000, z=z), hold))
        with patch.object(motion, "plan", lambda _: plan):
            row = leg(m, d, v, seed, reverse, dt, motion.trajectory(name, dt))
        result["legs"].append(row)
        if not row["ok"]:
            return dict(result, reason=row["reason"])
    return dict(result, ok=True, reason="ok")


def leg(m, d, v, seed, reverse, dt, commands):
    src, dest = ("target", "source") if reverse else ("source", "target")
    before = d.time
    trace = sha256()
    lo, hi = m.actuator_ctrlrange.T
    item = d.body("item")
    bodies = m.geom_bodyid
    fingers = {m.body(n).id for n in ("left", "right")}
    robot = set(range(1, m.body("right").id + 1))
    fixtures = {0, m.body("source").id, m.body("target").id}
    old, new = m.body(src).id, m.body(dest).id
    ctrl_offset = np.array([v.dx, v.dy, v.dz, 0, 0]) / 1000
    bias = np.array([0.0, 0.0, 9.81 * m.body_subtreemass[m.body("tool").id]])
    peak = best = grip_time = settled = 0
    overlap = max_speed = pad_peak = 0
    wrench = np.zeros(6)
    goal = d.body(dest)
    limit_speed = np.array(D["speed"]) * dt * 0.001 + 1e-12
    fmax, tmax = np.asarray(W["force_range"]), np.asarray(W["torque_range"])
    picked = raised = False
    reason = ""
    phases = {}
    last = d.ctrl.copy() if reverse else None
    rng = np.random.default_rng([seed, 66])
    fzero = rng.uniform(-0.05, 0.05, 3)
    measured = 0
    stride = round(0.02 / dt)
    for i, (phase, cmd) in enumerate(commands):
        ctrl = cmd + ctrl_offset
        if i == 0:
            start_z = ctrl[2]
            if not reverse:
                d.qpos[:5] = ctrl
                mj.mj_forward(m, d)
        if (ctrl < lo).any() or (ctrl > hi).any() or not np.isfinite(ctrl).all():
            return dict(ok=False, reason="travel")
        if last is not None and (abs(ctrl - last) > limit_speed).any():
            return dict(ok=False, reason="slew")
        last = ctrl
        d.ctrl[:] = ctrl
        mj.mj_step(m, d)
        # mj_step transforms and wrist sensor refer to the same pre-integration instant.
        f = d.sensordata[:3] - bias
        peak = max(peak, abs(f[2]))
        if i % stride == 0:
            q = W["force_quantum"]
            read = q * np.rint((f + fzero + rng.normal(0, 0.04, 3)) / q)
            measured = max(measured, abs(read[2]))
        if d.warning.number.any():
            reason = "solver_warning"
        elif np.any(abs(d.sensordata[:3]) > fmax) or np.any(
            abs(d.sensordata[3:]) > tmax
        ):
            reason = "sensor_range"
        elif abs(f[2]) > 15:
            reason = "wrist_limit"
        contacts = set()
        max_speed = max(max_speed, abs(d.qvel[2]) * 1000)
        for j, (a, b) in enumerate(bodies[d.contact.geom]):
            if a == item.id:
                contacts.add(b)
            elif b == item.id:
                contacts.add(a)
            if (a in fingers and b == item.id) or (b in fingers and a == item.id):
                overlap = max(overlap, -1000 * d.contact.dist[j])
                mj.mj_contactForce(m, d, j, wrench)
                pad_peak = max(pad_peak, abs(wrench[0]))
            if (a in robot and b in fixtures) or (b in robot and a in fixtures):
                reason = "tool_collision"
        x, y, z = item.xpos * 1000
        offset = goal.xmat.reshape(3, 3).T @ (item.xpos - goal.xpos) * 1000
        lateral = max(abs(offset[0]), abs(offset[1]))
        lift = z - BASE
        best = max(best, lift)
        tilt = math.degrees(math.acos(min(1.0, max(-1.0, item.xmat[8]))))
        raised = raised or lift > 49
        if 0 in contacts or (raised and old in contacts):
            reason = "drop"
        if (
            phase == "lift"
            and lift >= 50
            and tilt <= 10
            and fingers <= contacts
            and not fixtures & contacts
        ):
            grip_time += dt
            if grip_time >= 1 - 1e-8:
                picked = True
        else:
            grip_time = 0
        if (
            phase == "retreat"
            and new in contacts
            and d.qpos[2] > start_z
            and not robot & contacts
            and lateral <= 1.5
            and abs(offset[2]) <= 1
            and tilt <= 5
            and np.linalg.norm(d.qvel[-6:-3]) < 0.003
            and np.linalg.norm(d.qvel[-3:]) < 0.1
        ):
            settled += dt
        else:
            settled = 0
        trace.update(d.qpos.tobytes())
        phases[phase] = (
            round(x, 3),
            round(lift, 3),
            round(tilt, 2),
            round(sum(d.qpos[3:5]) * 1000, 3),
        )
        if reason:
            break
    elapsed = d.time - before
    if elapsed > 25:
        reason = reason or "timeout"
    success = picked and settled >= 0.4 - 1e-8 and not reason
    return dict(
        ok=bool(success),
        picked=picked,
        reason=reason
        or ("ok" if success else "unstable_seat" if picked else "grip_miss"),
        seconds=round(elapsed, 4),
        peak_N=round(float(peak), 4),
        max_speed_mm_s=round(float(max_speed), 4),
        error_mm=round(float(lateral), 3),
        settled=round(settled, 4),
        phases=phases,
        trace=trace.hexdigest(),
    )
