"""Two real contact legs sharing one live MuJoCo state. Inputs in mm and mg."""

from xml.etree import ElementTree as ET
from math import ceil, dist
from dataclasses import replace
import numpy as np
import mujoco as mj
from .. import path, policy, rig
from ..judge import Audit, Stop, require

DT = 0.001
SITES = policy.stations("cross")
SPEED = np.radians(path.SPEC["joint_speed_max_deg_s"])
LIMIT = np.radians(path.SPEC["joint_limit_abs_deg"])


def fixture(seed, mg):
    _, mu, dx, _ = rig.variation(seed)
    xml = ET.Element("mujoco")
    ET.SubElement(xml, "compiler", angle="radian", autolimits="true")
    ET.SubElement(
        xml,
        "option",
        timestep=str(DT),
        integrator="implicitfast",
        cone="elliptic",
        impratio="100",
    )
    ET.SubElement(
        ET.SubElement(xml, "default"), "geom", solref=".003 1", solimp=".96 .995 .0005"
    )
    world = ET.SubElement(xml, "worldbody")
    rig.robot(xml, world, "cross")
    for name in ("left", "right"):
        xml.find(f".//geom[@name='{name}']").set("friction", f"{mu} .001 .0001")
    for i, (x, y, z) in enumerate(SITES):
        pad = ET.SubElement(
            world, "body", name=f"pad{i}", mocap="true", pos=rig.mm((x, y, z))
        )
        rig.box(pad, f"seat{i}", (0, 0, -18), (175, 120, 16))
    rig.box(world, "tower", (-400, 600, 130), (200, 200, 260))
    item = ET.SubElement(world, "body", name="item", pos=rig.mm((-800 + dx, 600, 14)))
    ET.SubElement(item, "freejoint")
    rig.box(item, "target", (0, 0, 0), (35, 50, 20), mg / 1e6)
    return mj.MjModel.from_xml_string(ET.tostring(xml, encoding="unicode"))


def sweep(q, a, b):
    """Keep the current inverse branch when retargeting the empty return seat."""
    n = max(1, ceil(dist(a.tip, b.tip) / 6))
    knots = [q]
    for p in np.linspace(a.tip, b.tip, n + 1)[1:]:
        options = path.solutions("cross", tuple(p), 0)
        require(options, "reach")
        delta = (np.asarray(options) - knots[-1] + np.pi) % (2 * np.pi) - np.pi
        step = delta[np.argmin(np.max(abs(delta), axis=1))]
        require(
            max(abs(step)) <= np.radians(path.D["max_sample_joint_delta_deg"]), "branch"
        )
        knots.append(knots[-1] + step)
    duration = max(
        policy.duration(a, b, False), n * np.max(abs(np.diff(knots, axis=0)) / SPEED)
    )
    u = np.linspace(0, 1, max(1, ceil(1.876 * duration / DT)) + 1)
    f = u**3 * (10 - 15 * u + 6 * u**2)
    refs = np.column_stack(
        [np.interp(f, np.linspace(0, 1, n + 1), v) for v in np.array(knots).T]
    )
    gap = (a.gap + (b.gap - a.gap) * f) / 2000
    return refs, gap


def route(back, measured, q):
    # Same pick and release heights as the frozen arm. Only the return XY changes.
    moves = policy.plan("cross")
    if not back:
        for seg in path.segments("cross", False, DT):
            yield seg
            if seg[0].event == "rest":
                return
    else:
        a = next(m for m in moves if m.event == "rest")
        for b in moves[moves.index(a) + 1 :]:
            if b.tip[0] == SITES[2][0]:
                b = replace(
                    b,
                    tip=(*measured, b.tip[2]),
                    target=(*measured, 14) if b.event == "rest" else (),
                )
            refs, gap = sweep(q, a, b)
            yield b, refs, gap, 500 if b.event == "rest" else 180
            a, q = b, refs[-1]
            if b.event == "rest":
                return


class Transfer:
    def __init__(self, seed, mg):
        self.m = fixture(seed, mg)
        self.d = mj.MjData(self.m)
        self.audit = Audit(self.m, self.d, "cross")
        self.q = None

    def leg(self, dest, measured):
        d, m, a = self.d, self.m, self.audit
        start = d.time
        back = self.q is not None
        peak = 0.0
        try:
            require(
                a.returned == int(back) and dest in ((0, 2) if back else (1,)),
                "sequence",
            )
            # Scoring uses the physical seat center, never fed back into the motion plan.
            a.sites[dest] = tuple(d.mocap_pos[dest] * 1000)
            for b, refs, gap, hold in route(back, measured, self.q):
                if self.q is None:
                    d.qpos[:6] = refs[0]
                    d.qpos[6:8] = gap[0]
                else:
                    require(np.allclose(self.q, refs[0], atol=1e-8, rtol=0), "jump")
                vel = np.diff(refs, axis=0) / DT
                require(
                    np.all(abs(vel) <= SPEED + 1e-8) and np.all(abs(refs) <= LIMIT),
                    "joint_limit",
                )
                require(
                    min(gap) >= 0.003
                    and max(gap) <= 0.046
                    and max(abs(np.diff(gap))) / DT <= 0.025001,
                    "gap",
                )
                if b.label == "open":
                    a.release()
                for i in range(len(vel) + hold):
                    j = min(i, len(vel))
                    d.qpos[:6] = refs[j]
                    d.qvel[:6] = vel[j] if i < len(vel) else 0
                    d.ctrl[:] = gap[j]
                    mj.mj_step1(m, d)
                    d.qfrc_applied[:6] = d.qfrc_bias[:6]
                    mj.mj_step2(m, d)
                    peak = max(peak, abs(d.actuator_force[0]), abs(d.actuator_force[1]))
                    require(peak <= 6.0001 and d.time <= 120, "limit")
                    if a.carry:
                        require(30 < sum(d.qpos[6:8]) * 1000 < 43, "grip_feedback")
                    a.step(b, i >= len(vel))
                    if i % 20 == 0:
                        require(
                            not d.warning.number.any() and np.isfinite(d.qpos).all(),
                            "solver",
                        )
                self.q = refs[-1]
                if b.event == "grasp":
                    require(
                        policy.held(sum(d.qpos[6:8]) * 1000, d.actuator_force),
                        "grip_signal",
                    )
                a.check(replace(b, target=a.sites[dest]) if b.event == "rest" else b)
                if b.event == "grasp":
                    a.destination = f"seat{dest}"
            require(
                a.returned == int(back) + 1 and not d.warning.number.any(), "incomplete"
            )
            reason = "ok"
        except Stop as err:
            reason = str(err)
        return dict(
            ok=reason == "ok",
            reason=reason,
            from_s=round(start, 4),
            to_s=round(d.time, 4),
            peak_N=float(peak),
            dest=dest,
            events=a.events[int(back) * 2 :],
        )
