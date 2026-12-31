"""Simulation-only development metrology. No command is sent to hardware."""

import math
import mujoco as mj
import numpy as np
from .model import make, variation, BASE, W, D
from .motion import trajectory


def trial(name, seed, dt=0.001, render=None):
    v = variation(seed)
    m = make(name, v, dt)
    d = mj.MjData(m)
    # Ideal static weight compensation for the known mechanism, excluding item.
    m.actuator_biasprm[2, 0] = 9.81 * m.body_subtreemass[m.body("z_slide").id]
    lo, hi = m.actuator_ctrlrange.T
    item = d.body("item")
    bodies = m.geom_bodyid
    fingers = {m.body(n).id for n in ("left", "right")}
    robot = set(range(1, m.body("right").id + 1))
    fixtures = {0, m.body("source").id, m.body("target").id}
    old, new = m.body("source").id, m.body("target").id
    ctrl_offset = np.array([v.dx, v.dy, v.dz, 0, 0]) / 1000
    bias = np.array([0.0, 0.0, 9.81 * m.body_subtreemass[m.body("tool").id]])
    peak = best = grip_time = settled = 0
    overlap = max_speed = pad_peak = 0
    wrench = np.zeros(6)
    goal = d.body("target")
    limit_speed = np.array(D["speed"]) * dt * 0.001 + 1e-12
    fmax, tmax = np.asarray(W["force_range"]), np.asarray(W["torque_range"])
    picked = raised = False
    reason = ""
    phases = {}
    last = None
    rng = np.random.default_rng([seed, 66])
    fzero = rng.uniform(-0.05, 0.05, 3)
    measured = 0
    stride = round(0.02 / dt)
    for i, (phase, cmd) in enumerate(trajectory(name, dt)):
        ctrl = cmd + ctrl_offset
        if i == 0:
            start_z = ctrl[2]
            d.qpos[:5] = ctrl
            mj.mj_forward(m, d)
            if render:
                render(m, d, phase)
        if (ctrl < lo).any() or (ctrl > hi).any() or not np.isfinite(ctrl).all():
            raise ValueError("outside permitted travel")
        if last is not None and (abs(ctrl - last) > limit_speed).any():
            raise ValueError("target slew limit")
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
        if render and i % round(0.04 / dt) == 0:
            render(m, d, phase)
        phases[phase] = (
            round(x, 3),
            round(lift, 3),
            round(tilt, 2),
            round(sum(d.qpos[3:5]) * 1000, 3),
        )
        if reason:
            break
    success = picked and settled >= 0.4 - 1e-8 and not reason
    return dict(
        name=name,
        seed=seed,
        step_ms=dt * 1000,
        picked=int(picked),
        seated=int(success),
        reason=reason
        or ("ok" if success else "unstable_seat" if picked else "grip_miss"),
        seconds=round(d.time, 4),
        peak_z_n=round(peak, 4),
        read_peak_z_n=round(measured, 4),
        peak_single_contact_n=round(pad_peak, 5),
        max_pad_overlap_mm=round(overlap, 5),
        max_z_mm_s=round(max_speed, 4),
        best_mm=round(best, 3),
        error_mm=round(lateral, 3),
        final_tilt=round(tilt, 3),
        settled_s=round(settled, 4),
        phases=phases,
    )
