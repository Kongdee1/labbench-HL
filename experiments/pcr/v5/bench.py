"""External dry test loads, separate from the work-order controller."""

import numpy as np
import mujoco as mj
from ..v3.model import PARK, setup, tostring, STEP
from ..v3.cell import fixture
from .model import head, flex_mm, stiffness, LEVER
from .cell import Cell


def compliance(variant, force, axis):
    root, w, a, eq = setup("Static witness")
    head(w, a, eq, PARK, variant)
    m = mj.MjModel.from_xml_string(tostring(root, encoding="unicode"))
    d = mj.MjData(m)
    d.ctrl[:] = d.qpos[m.jnt_qposadr[m.actuator_trnid[:, 0]]]
    dof = m.joint(axis).dofadr[0]
    mj.mj_step(m, d, nstep=400)
    zero = d.qpos[-2:].copy()
    d.qfrc_applied[dof] = force * LEVER * 0.001
    mj.mj_step(m, d, nstep=400)
    actual = flex_mm(d.qpos[-2:] - zero)
    estimate = force / stiffness(variant)
    d.qfrc_applied[:] = 0
    mj.mj_step(m, d, nstep=400)
    residual = flex_mm(d.qpos[-2:] - zero)
    return dict(
        axis=axis,
        variant=variant,
        force_N=force,
        tip_mm=actual,
        estimate_mm=estimate,
        residual_mm=residual,
        ok=abs(actual - estimate) < 0.001
        and residual < 0.001
        and not d.warning.number.any(),
    )


def pull(variant, kind, seed, missing):
    # Ramp on a released coupon in an isolated load frame. Missing keepers
    # are challenged here only; the actual order stops before any pry.
    c = Cell(kind, fixture(seed, kind), variant, fault="unlocked" if missing else "")
    for _ in c.run("place"):
        pass
    if c.last["reason"] != ("unlocked" if missing else "ok"):
        raise ValueError(c.last)
    m, d = c.m, c.d
    tid = m.body("tube").id
    trail = []
    for i in range(round(0.25 / STEP)):
        t = (i + 1) * STEP
        force = 10 * min(1, t / 0.05, max(0, (0.15 - t) / 0.05))
        d.xfrc_applied[tid, 2] = force
        mj.mj_step(m, d)
        bad = c.observe()
        if bad or d.warning.number.any():
            raise ValueError(bad)
        trail.append([t, force, d.qpos[3] * 1000, *c.load[10:12], c.reaction])
        if abs(trail[-1][2]) > 0.15:
            break
    v = np.asarray(trail)
    reached = len(v) == round(0.25 / STEP)
    proof = bool(v[:, 3:5].max() > 0.02)
    ok = (
        (not proof and not reached and v[-1, 2] > 0.15)
        if missing
        else (reached and proof and abs(v[-1, 2]) < 0.01 and v[:, 5].max() <= 35)
    )
    return dict(
        kind=kind,
        variant=variant,
        missing=missing,
        peak_N=v[:, 1].max(),
        travel_mm=v[:, 2].max(),
        keeper_N=v[:, 3:5].max(),
        ok=bool(ok),
    ), v


def repeat(args):
    """Short, physically integrated block, never extrapolated to measured life."""
    v, k, seed, count = args
    c = Cell(k, fixture(seed, k), v, [13, 67])
    data = []
    for op in ["place"] + ["open", "close"] * count + ["return"]:
        for _ in c.run(op):
            pass
        o = c.last
        data.append(
            dict(
                variant=v,
                kind=k,
                cycle=c.visits + int(op == "open"),
                op=op,
                reason=o["reason"],
                elapsed_s=round(c.d.time, 6),
                tool_N=o["tool_N"],
                stress_MPa=o["stress_MPa"],
                min_MPa=o["bend_min_MPa"],
                max_MPa=o["bend_max_MPa"],
                residual_mm=round(flex_mm(c.d.qpos), 8),
                strength_ok=o["strength_ok"],
                fatigue_ok=o["fatigue_ok"],
            )
        )
        if o["reason"] != "ok":
            break
    return data
