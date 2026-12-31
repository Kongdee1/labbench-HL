"""Replay v1 transfer commands on the independent MuJoCo contact rig."""

import json
import math
from collections import Counter
import subprocess
import functools
import numpy as np
import mujoco as mj
from rig import rig, HERE, A, T


@functools.cache
def plans():
    return json.loads(subprocess.check_output(["node", HERE / "routes.js"]))["routes"]


def target(state):
    q = []
    for i in "012":
        z = (state["x" + i] + state["z" + i]) * 0.001
        q.extend((state["y" + i] * 0.001, state["turn" + i], z / 3, 2 * z / 3, z))
    return np.array(q + [state[k] * 0.001 for k in "xyz"])


def path(f, dt):
    steps = plans()[str(f)]
    frames = []
    for e in steps:
        # The metering tool stays parked. Skip the dosing dwell, keep both fork exchanges.
        if e["name"].startswith(
            ("移液头", "吸取", "横移", "下降至", "分配", "退出接收", "复核体积")
        ):
            continue
        a, b = map(target, [e["start"], e["end"]])
        n = round(e["dt"] / dt)
        u = np.arange(n)[:, None] / n
        q = a + (b - a) * u**3 * (10 - 15 * u + 6 * u**2)
        v = (b - a) * 30 * u**2 * (1 - u) ** 2 / (n * dt)
        frames.append((e, q, v))
    return frames


def initial(model, q):
    d = mj.MjData(model)
    d.qpos[:18] = q
    d.qpos[22:25] = q[15:] + [0, T["height"] * 0.001, 0]
    mj.mj_forward(model, d)
    return d


def expected(a, b):
    a, b = sorted((a, b))
    return (
        (a == "bottle.body" and b == "tray.plate")
        or (".deck" in a and b.startswith("tray.foot"))
        or (".tine" in a and b == "tray.plate")
    )


def brief(m, d):
    p = d.qpos
    angle = math.degrees(math.acos(min(1, max(-1, 1 - 2 * (p[26] ** 2 + p[28] ** 2)))))
    return np.array([angle, np.linalg.norm(p[[15, 17]] - p[[22, 24]]) * 1000])


def dynamic(
    f=4, id="gl250", drop=0, block=0, gust=False, dt=0.001, restart="", debug=False
):
    m = rig(id, drop, block, dt)
    segments = path(f, dt)
    if restart:
        # Independent tests start on a fixed support, never splice over a failure.
        label = {"H12": "H12 · 核对", "H23": "H23 · 核对", "B": "B · 核对"}[restart]
        idx = next(
            i for i, (e, _, _) in enumerate(segments) if e["name"].startswith(label)
        )
        segments = segments[idx:]
    d = initial(m, segments[0][1][0])
    names = [m.geom(i).name for i in range(m.ngeom)]
    gain = -m.actuator_biasprm[:, 2] / m.actuator_gainprm[:, 0]
    rows = []
    events = []
    marks = []
    checks = []
    seen = set()
    peak = np.zeros(4)
    stop = "end"
    stalled = np.full(3, np.inf)
    observed = Counter()
    max_force = 0
    contact_force = np.zeros(6)
    force_pair = ""

    stride = round(0.005 / dt)

    def event(kind, parts="", point=None, value=0):
        key = kind, parts
        if key not in seen:
            seen.add(key)
            events.append(
                dict(
                    time=round(d.time, 4),
                    kind=kind,
                    pair=parts,
                    point=point,
                    value=round(value, 4),
                    step=len(marks) - 1,
                )
            )

    for e, q, v in segments:
        name = e["name"]
        marks.append([round(d.time, 4), e["phase"], name])
        if debug:
            print(
                round(d.time, 2),
                name,
                np.round(d.qpos[15:18] * 1000, 1),
                np.round(brief(m, d), 2),
                flush=True,
            )
        ctrl = q[:, :15] + v[:, :15] * gain
        for k, u in enumerate(ctrl):
            d.ctrl[:] = u
            if gust and name.startswith("H23"):
                d.xfrc_applied[-1, 2] = A["gustN"] if k * dt < A["gustSeconds"] else 0.0
            mj.mj_step(m, d)
            if k % stride and k != len(ctrl) - 1:
                continue
            p = d.qpos
            err = np.abs(q[k, 4:15:5] - p[4:15:5]) * 1000
            stall = (err > 5) & (np.abs(d.qvel[4:15:5]) < 0.02)
            stalled = np.where(stall, np.minimum(stalled, d.time), np.inf)
            angle, slip = brief(m, d)
            error = np.linalg.norm(p[[15, 17]] - q[k, [15, 17]]) * 1000
            peak = np.maximum(peak, [angle, slip, error, err.max()])
            loads = set()
            sample_force = 0.0
            actual = set()
            for j, c in enumerate(d.contact):
                a, b = names[c.geom1], names[c.geom2]
                if c.efc_address < 0:
                    continue
                if expected(a, b):
                    if a.startswith("tray."):
                        actual.add(b)
                    if b.startswith("tray."):
                        actual.add(a)
                    if a.startswith("tray."):
                        loads.add(b.split(".")[0])
                    elif b.startswith("tray."):
                        loads.add(a.split(".")[0])
                else:
                    pair = " / ".join(sorted([a, b]))
                    mj.mj_contactForce(m, d, j, contact_force)
                    sample_force = max(sample_force, float(contact_force[0]))
                    if sample_force > max_force:
                        max_force = sample_force
                        force_pair = pair
                    event(
                        "collision",
                        pair,
                        (c.pos * 1000).round(2).tolist(),
                        -c.dist * 1000,
                    )
            if slip > T["width"] / 2:
                event(
                    "offCentre", point=(p[22:25] * 1000).round(2).tolist(), value=slip
                )
            if angle > 10:
                event(
                    "unstable", point=(p[22:25] * 1000).round(2).tolist(), value=angle
                )
            if angle >= 60:
                event("tip", point=(p[22:25] * 1000).round(2).tolist(), value=angle)
                stop = "tip"
            if d.time - stalled.min() >= 0.10:
                event("jam", "L" + str(int(stalled.argmin()) + 1), value=err.max())
                stop = "jam"
            if error > 95 and stop == "end":
                event("lost", value=error)
                stop = "lost"
            if k == len(ctrl) - 1 and (
                name.startswith("H") or name.startswith("目标层")
            ):
                support = name[:3] if name.startswith("H") else "L3"
                wanted = (
                    support + ".deck"
                    if support != "L3"
                    else "L3.F" + str(6 - f) + ".deck"
                )
                ok = (
                    wanted in actual
                    and "bottle.body" in actual
                    and not any(".tine" in n for n in actual)
                    and max(slip, error) <= 5
                    and angle <= 10
                )
                checks.append([support, round(error, 3), round(slip, 3), bool(ok)])
                if not ok:
                    event("placement", support, value=max(error, slip))
                    stop = "placement"
            if "换向" in name:
                observed["turnSamples"] += 1
            observed["samples"] += 1
            if (
                k % round(0.04 / dt) == 0
                or k == len(ctrl) - 1
                or stop != "end"
                or sample_force
                or (events and events[-1]["time"] == round(d.time, 4))
            ):
                rows.append(
                    [
                        round(d.time, 4),
                        *p.copy().tolist(),
                        angle,
                        slip,
                        error,
                        err.max(),
                        "+".join(sorted(loads)),
                        sample_force,
                    ]
                )
            if stop != "end":
                break
        if stop != "end":
            break
    if np.any(d.warning.number):
        raise ValueError("MuJoCo solver warning")
    return dict(
        id=id,
        f=f,
        drop=drop,
        block=block,
        gust=gust,
        dt=dt,
        restart=restart,
        stop=stop,
        duration=round(d.time, 4),
        passed=stop == "end" and not events and all(x[3] for x in checks),
        samples=observed["samples"],
        maxForce=round(max_force, 3),
        forcePair=force_pair,
        turnSamples=observed["turnSamples"],
        peak=peak.round(3).tolist(),
        events=events,
        checks=checks,
        marks=marks,
        rows=rows,
    )
