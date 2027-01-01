"""Dry, generic component tests. All components use model.head with the same dimensions."""

from math import cos, sin, radians, degrees, pi
import numpy as np
import mujoco as mj
from ..v3.model import (
    setup,
    sub,
    tostring,
    body,
    shape,
    slide,
    drive,
    DT,
    SUB,
    HEIGHT,
    OFFSET,
    HEAD,
)
from ..v3.motion import Path
from .strength import Gauge
from .model import head, flex_mm, radius

TASKS = ("top", "under", "toe", "twist", "ring", "cover", "button", "panel")


def tools(task, variant, shift=0):
    root, w, a, eq = setup(task)
    R = radius(variant)
    mount = w
    if task in ("ring", "cover"):
        lid = task == "cover"
        reach = 45 if lid else 17
        b = body(
            w,
            "pivot",
            (0, 0, 0),
            0.045 if lid else 0.005,
            (reach * 0.45, 8, reach * 0.45),
            (0, reach * 0.45, 0),
        )
        sub(
            b,
            "joint",
            name="angle",
            type="hinge",
            axis="1 0 0",
            range="0 105",
            frictionloss=".016" if lid else ".009",
            damping=".00085",
            armature=".000002",
        )
        if lid:
            shape(b, "door", (0, 18, 0), (14, 18, 1.8))
            shape(b, "neck", (0, 40, 0), (1.5, 4, 1))
            shape(w, "housing", (0, 14, -13), (15, 18, 10))
        else:
            for side in (-1, 1):
                shape(b, "ring" + str(side), (side * 4, 7, 0), (1, 8, 0.7))
            shape(b, "root", (0, 0, 0), (4, 1, 0.7))
            shape(w, "dummy", (0, 6, -12), (18, 9), "cylinder")
        shape(b, "lip", (0, reach, 0), (5, 1.5, 0.8))
        for side in (-1, 1):
            shape(
                w,
                "hinge" + str(side),
                (side * (16 if lid else 7), 0, 0),
                (1.65, 1.5),
                "cylinder",
                euler="0 90 0",
            )

        def point(angle, slack=0, off=0):
            q = radians(angle)
            h = -(0.8 + R + slack)
            return (
                -OFFSET + off,
                shift + reach * cos(q) - h * sin(q),
                reach * sin(q) + h * cos(q) - HEIGHT,
            )

        at = (*point(0, 0.07, -12), 4)
        p = Path((0, *at))
        p.move("engage", point(0, 0.07))
        for u in np.linspace(0.0025, 1, 400):
            p.move(
                "lift",
                point((95 if lid else 58) * u * u * (3 - 2 * u)),
                seconds=DT,
                rest=0,
            )
        stop = 95 if lid else 58
        p.move("unload", point(stop, 1.4))
        p.move("exit", point(stop, 1.4, -14))
    elif task in ("button", "panel"):
        panel = task == "panel"
        shape(w, "console", (0, 0, -6.2), (16, 18, 3))
        for i in (-1, 0, 1):
            c = body(w, "key" + str(i), (0, 10 * i, 0), 0.003, (4, 4, 4), gravcomp="1")
            slide(
                c,
                "key" + str(i),
                (0, 0, -1),
                0,
                3,
                stiffness="800" if panel else "600",
                damping="1.8",
            )
            shape(c, "face" + str(i), (0, 0, 0), (9 if panel else 4, 3, 1))
        at = (-OFFSET, shift, 4, 4)
        p = Path((0, *at))
        p.move("align", (-OFFSET, shift, 2 + R - HEIGHT), velocity=120)
        p.move(
            "press",
            (-OFFSET, shift, 1 + R - HEIGHT - (0.65 if panel else 1.6)),
            velocity=23,
        )
        if panel:
            p.move("swipe", (-OFFSET + 7, shift, 1 + R - HEIGHT - 0.65), velocity=32)
        p.wait("confirm", 0.12)
        p.move("release", (-OFFSET, shift, 4), velocity=100)
    elif task in ("top", "under", "toe"):
        inv = task == "under"
        if inv:
            mount = sub(w, "body", name="mount", euler="180 0 0")
        b = body(w, "plunger", (0, 0, 0), 0.008, (6, 5, 5), gravcomp="1")
        slide(
            b, "travel", (0, 0, -1 if inv else 1), 0, 25, stiffness="8", damping=".12"
        )
        shape(b, "part", (0, 0, -4 if inv else 4), (7, 5, 2))
        shape(b, "shaft", (0, 0, 9 if inv else -9), (3, 3, 11))
        for side in (-1, 1):
            shape(
                w, "guide" + str(side), (side * 6, 0, 12 if inv else -12), (2.8, 8, 4)
            )
        if task == "toe":
            at = (0, -14, 1.72, 7.27)
            p = Path((0, *at))
            p.move("under", (0, shift, 1.72))
        else:
            at = (0, shift, 18, 9)
            p = Path((0, *at))
            p.move("approach", (0, shift, 1.72))
            p.move("grasp", gap=6.66)
        p.move("pull", (0, shift, 19), velocity=118)
        p.wait("confirm", 0.12)
        p.move("seat", (0, shift, 1.72), velocity=108)
        if task == "toe":
            p.move("exit", at[:3])
        else:
            p.move("release", gap=9)
            p.move("withdraw", at[:3])
    elif task == "twist":
        base = body(w, "turntable", (0, 0, 0), 0.09, (12, 12, 12))
        sub(
            base,
            "joint",
            name="spin",
            type="hinge",
            axis="0 0 1",
            range="-380 10",
            damping=".00025",
        )
        drive(a, "spin", 2.5, 0.013, 0.04)
        shape(base, "bottle", (0, 0, -14), (11, 12), "cylinder")
        shape(base, "bottleMark", (0, -11, -15), (1.3, 0.2, 8))
        shape(base, "platen", (0, 0, -28), (15, 2), "cylinder")
        b = body(base, "plug", (0, 0, 0), 0.006, (5, 5, 6))
        sub(
            b,
            "joint",
            name="turn",
            type="hinge",
            axis="0 0 1",
            frictionloss=".0018",
            damping=".00002",
        )
        slide(b, "rise", (0, 0, 1), -0.25, 25, damping=".012")
        sub(
            eq,
            "joint",
            name="thread",
            joint1="rise",
            joint2="turn",
            polycoef=f"0 {.002/(2*pi)} 0 0 0",
            solref=".00055 1",
            solimp=".999 .9999 .0001",
        )
        shape(b, "cap", (0, 0, 4), (7, 7, 3))
        shape(w, "base", (0, 0, -33), (19, 19, 2))
        at = (0, shift, 15, 9)
        p = Path((0, *at))
        p.move("approach", (0, shift, 0.36))
        p.move("grasp", gap=6.55)
        p.move("twist", (0, shift, 2.36), pin=-2 * pi * 1000, seconds=1.3, rest=0.08)
        p.move("remove", (0, shift, 14), velocity=68)
    else:
        raise ValueError(task)
    p.wait("rest", 0.208)
    head(mount, a, eq, at, variant)
    return mj.MjModel.from_xml_string(tostring(root, encoding="unicode")), p


def run(task, variant, shift=0):
    m, p = tools(task, variant, shift)
    d = mj.MjData(m)
    gauge = Gauge(m, variant)
    clock = 0
    bend = int(m.joint("bend").qposadr[0])
    d.ctrl[:] = d.qpos[m.jnt_qposadr[m.actuator_trnid[:, 0]]]
    mj.mj_step(m, d, nstep=60)
    buf = np.empty(6)
    names = [m.geom(i).name for i in range(m.ngeom)]

    def row(t):
        return [t, *d.qpos.tolist(), *forces]

    forces = [0.0] * 3
    frames = [row(0)]
    peak = deformation = 0.0
    failure = None
    released = False
    hits = 0
    bilateral = 0
    angles = 0.0
    for i, (stage, ctrl) in enumerate(p.rows(), 1):
        if task == "twist" and stage == "remove" and not released:
            if abs(d.qpos[1] - 2 * pi) > 0.055 or abs(d.qpos[2] - 0.002) > 0.00012:
                failure = "thread"
                break
            d.eq_active[0] = 0
            released = True
        start = d.ctrl.copy()
        goal = ctrl[-m.nu :]
        if np.any(goal < m.actuator_ctrlrange[:, 0]) or np.any(
            goal > m.actuator_ctrlrange[:, 1]
        ):
            raise ValueError("range")
        for k in range(SUB):
            d.ctrl[:] = start + (goal - start) * ((k + 1) / SUB)
            mj.mj_step(m, d)
            forces = [0.0] * 3
            for j, ij in enumerate(d.contact.geom.tolist()):
                u, v = (names[b] for b in ij)
                if v.startswith(("pad", "toe", "beak")):
                    u, v = v, u
                mj.mj_contactForce(m, d, j, buf)
                if u == "beak" and v in ("lip", "face0"):
                    forces[2] += buf[0]
                elif u.startswith(("pad", "toe")) and v in ("part", "cap"):
                    forces[int(u[-1] == "R")] += buf[0]
                else:
                    failure = f"{u}/{v}"
            clock += 4
            if forces[2] or failure:
                gauge.step(m, d, clock)
            peak = max(peak, *forces)
            deformation = max(deformation, flex_mm(d.qpos[bend : bend + 2]))
            if max(forces[:2]) > HEAD["jaw_stop"] or forces[2] > HEAD["nose_stop"]:
                failure = "force"
        if d.warning.number.any():
            raise ValueError("solver")
        frames.append(row(i))
        if forces[2] > 0.005:
            hits += 1
        if min(forces[:2]) > 0.02:
            bilateral += 1
        if task == "twist":
            angles = max(angles, abs(degrees(d.qpos[0] + d.qpos[1])))
        if failure:
            break
    f = np.asarray(frames, np.float32)
    if task in ("ring", "cover"):
        unit = "deg"
        value = degrees(f[-1, 1])
        ok = (
            value >= (90 if task == "cover" else 45)
            and hits > 10
            and not f[-100:, -1].any()
        )
    elif task in ("top", "under", "toe"):
        col = 1 + int(m.joint("travel").qposadr[0])
        unit = "mm"
        value = f[:, col].max() * 1000
        ok = (
            value > 15
            and bilateral > 10
            and abs(f[-1, col]) < 0.0002
            and not f[-100:, -3:].any()
        )
    elif task == "twist":
        unit = "mm"
        value = f[-1, 3] * 1000
        ok = released and value > 11 and angles < 4 and bilateral > 500
    else:
        unit = "mm"
        value = f[:, 2].max() * 1000
        ok = (
            value > (0.45 if task == "panel" else 1.25)
            and hits > 50
            and np.abs(f[:, [1, 3]]).max() < 0.0001
            and abs(f[-1, 2]) < 0.00008
        )
        if task == "panel":
            ok = (
                ok
                and np.ptp(f[f[:, -1] > 0.01, 1 + int(m.joint("x").qposadr[0])]) > 0.005
            )
    return dict(
        task=task,
        **gauge.result(),
        variant=variant,
        deflection_mm=round(deformation, 8),
        shift_mm=shift,
        steps=len(f) - 1,
        phases=[v for v in p.phases if v[0] < len(f) - 1],
        peak_N=round(float(peak), 6),
        value=round(float(value), 5),
        unit=unit,
        rotation_slip_deg=round(angles, 5),
        reason=failure or ("ok" if ok else "incomplete"),
    ), f
