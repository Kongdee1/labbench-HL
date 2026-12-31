"""Serial simulation worker. Six prescribed joints, compliant fingers and passive workpieces."""

from pathlib import Path
import hashlib
import json
import numpy as np
import mujoco as mj
from . import rig, policy, path
from .judge import Audit, Stop, require, error

HERE = Path(__file__).resolve().parent


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_tool(d, audit, b, fault):
    if not b.event:
        return
    i = b.target[0]
    if b.event == "lock":
        seated = f"seat{i}" in audit.support
        aligned = (
            error(d.body(f"module{i}"), d.body("flange").xpos * 1000 - [0, 0, 85]) <= 1
        )
        require(
            policy.lock_allowed(
                "wrong" if fault == "wrong_tool" else f"tool{i}",
                f"tool{i}",
                seated,
                aligned,
                any(d.eq_active),
            ),
            "dock_denied",
        )
        d.eq_active[i] = fault != "unlocked"
        require(d.eq_active[i], "unlocked")
    if b.event == "unlock":
        require(f"seat{i}" in audit.support and d.eq_active[i], "no_support")
        d.eq_active[i] = False


def run(task, seed=0, baseline=False, dt=0.001, fault="", frames=None):
    m = rig.build(task, seed, dt)
    d = mj.MjData(m)
    audit = Audit(m, d, task)
    phases = []
    peak = 0.0
    torque = 0.0
    step = 0
    reason = "ok"
    carrying = False
    locked = None
    speed = np.radians(path.SPEC["joint_speed_max_deg_s"])
    bounds = np.radians(path.SPEC["joint_limit_abs_deg"])
    try:
        state = policy.guard(
            ready=fault != "busy",
            estop=fault == "estop",
            clear=fault != "occupied",
            identity="B" if fault == "wrong_item" else "A",
            expected="A",
            fresh=fault != "stale",
            mass_g=900 if fault == "overload" else 50,
        )
        require(state == "ok", state)
        if fault == "out_of_reach":
            require(path.solutions(task, (1700.0, 600.0, 300.0), 0), "travel")
        for b, refs, gap, hold in path.segments(task, baseline, dt):
            phases.append(b.label)
            if step == 0:
                d.qpos[:6] = refs[0]
                if task != "change":
                    d.qpos[6:8] = gap[0]
            if b.label in ("open", "release"):
                audit.release()
                carrying = False
            vel = np.diff(refs, axis=0) / dt
            require(
                np.all(abs(vel) <= speed + 1e-8) and np.all(abs(refs) <= bounds),
                "joint_limit",
            )
            require(
                np.all((gap >= 0.003) & (gap <= 0.046))
                and max(abs(np.diff(gap))) / dt <= 0.025001,
                "jaw_limit",
            )
            for k in range(len(vel) + hold):
                if fault == "interrupt" and step >= round(0.4 / dt):
                    raise Stop("estop")
                j = min(k, len(vel))
                d.qpos[:6] = refs[j]
                d.qvel[:6] = vel[j] if k < len(vel) else 0
                if task != "change":
                    d.ctrl[:] = gap[j]
                # Cancel gravity/Coriolis bias on prescribed arm DOFs only.
                # Without this the solver treats the servo as falling for one tick.
                mj.mj_step1(m, d)
                d.qfrc_applied[:6] = d.qfrc_bias[:6]
                mj.mj_step2(m, d)
                step += 1
                torque = max(torque, abs(d.qfrc_constraint[5]))
                if task == "screw":
                    # Simulated torque channel only. No real load rating is inferred.
                    observed = (
                        0.4
                        if fault == "jam" and b.label == "operate"
                        else abs(d.qfrc_constraint[5])
                    )
                    require(observed < 0.25, "torque_stop")
                if locked is not None:
                    lock_switch = bool(d.eq_active[locked]) and fault != "lost_lock"
                    require(lock_switch, "lock_feedback")
                if carrying:
                    sensed_gap = (
                        58 if fault == "slip" and k >= 5 else sum(d.qpos[6:8]) * 1000
                    )
                    require(30 < sensed_gap < 43, "grip_feedback")
                if d.time > 120:
                    raise Stop("timeout")
                if task != "change":
                    peak = max(peak, abs(d.actuator_force[0]), abs(d.actuator_force[1]))
                    require(peak <= 6.0001, "force")
                audit.step(b, k >= len(vel))
                if step % 20 == 0 or step == 1:
                    require(
                        not d.warning.number.any() and np.isfinite(d.qpos).all(),
                        "solver",
                    )
                    if frames is not None and (
                        step == 1 or step % round(0.08 / dt) == 0
                    ):
                        frames.append(
                            dict(
                                t=round(d.time, 4),
                                phase=b.label,
                                xyz=(1000 * d.geom_xpos).round(2).tolist(),
                                rotation=d.geom_xmat.round(5).tolist(),
                                active=d.eq_active.tolist(),
                            )
                        )
            if b.event == "grasp":
                require(
                    policy.held(
                        0 if fault == "no_grip" else sum(d.qpos[6:8]) * 1000,
                        d.actuator_force,
                    ),
                    "grip_signal",
                )
                carrying = True
            if task == "change":
                check_tool(d, audit, b, fault)
                if b.event == "lock":
                    locked = b.target[0]
                if b.event == "unlock":
                    locked = None
            audit.check(b)
        require(not d.warning.number.any() and np.isfinite(d.qpos).all(), "solver")
        audit.finish()
    except Stop as e:
        reason = str(e)
    return dict(
        task=task,
        seed=seed,
        dt=dt,
        baseline=baseline,
        fault=fault,
        reason=reason,
        steps=step,
        seconds=round(d.time, 4),
        peak_q6_constraint_Nm=round(float(torque), 6),
        peak_finger_N=round(float(peak), 4),
        phases=phases,
        events=audit.events,
    )


if __name__ == "__main__":
    import sys

    for t in sys.argv[1:] or policy.TASKS:
        r = run(t)
        print(json.dumps(r), flush=True)
