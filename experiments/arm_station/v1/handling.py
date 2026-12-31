"""Continuous three-carrier contact simulation. Geometry mm, API mass mg, MuJoCo SI."""

from functools import lru_cache
from math import acos, degrees, hypot, sqrt
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from experiments.arm_tasks.v1 import rig, policy
from experiments.arm_tasks.v1.flow.arm import sweep, SPEED, LIMIT
from experiments.arm_tasks.v1.judge import Stop, require, angle
from experiments.arm_metering.v1 import motion

PAN = (73, 603, 74)
HOME = (73, 603, 373)
RACK = [(-605, y, 35) for y in (450, 600, 750)]
OUT = [(620, y, 35) for y in (450, 600, 750)]
WIDTH = 44
TARE = 52000
RADIUS = 19
AREA = np.pi * RADIUS**2
DEPTH = 56  # usable cylindrical height from bottom to underside of closed cover
OPEN = 62
CLOSE = 41


def cell(seed, dt):
    xml = ET.Element("mujoco")
    ET.SubElement(xml, "compiler", angle="radian", autolimits="true")
    ET.SubElement(
        xml,
        "option",
        timestep=str(dt),
        integrator="implicitfast",
        cone="elliptic",
        impratio="100",
    )
    ET.SubElement(
        ET.SubElement(xml, "default"), "geom", solref=".004 1", solimp=".96 .995 .0005"
    )
    w = ET.SubElement(xml, "worldbody")
    rig.robot(xml, w, "cross")
    _, mu, dx, _ = rig.variation(seed)
    for pad in ("left", "right"):
        xml.find(f".//geom[@name='{pad}']").set("friction", f"{mu} .001 .0001")
    for i, (x, y, z) in enumerate(RACK + OUT + [PAN]):
        rig.box(w, f"seat{i}", (x, y, z - 8), (90, 90, 16))
    for i, (x, y, z) in enumerate(RACK):
        cup = ET.SubElement(
            w, "body", name=f"cup{i}", pos=rig.mm((x + dx * (-1) ** i, y, z + 30))
        )
        ET.SubElement(cup, "freejoint")
        rig.box(cup, f"shell{i}", (0, 0, 0), (WIDTH, WIDTH, 60), TARE / 1e6)
    for i, x in enumerate((-310, 366)):
        rig.box(w, f"wall{i}", (x, 600, 100), (80, 340, 200))
    return mj.MjModel.from_xml_string(ET.tostring(xml, encoding="unicode"))


@lru_cache(maxsize=24)
def trajectory(i, loaded, dt):
    src, dst = (PAN, OUT[i]) if loaded else (RACK[i], PAN)

    def move(label, p, z=None, grip=False):
        return policy.Move(
            label, (*p[:2], p[2] if z is None else z), gap=CLOSE if grip else OPEN
        )

    start = move("home", HOME)
    actions = [
        move("above", src, 373),
        move("approach", src, src[2] + 14),
        move("grip", src, src[2] + 14, True),
        # Clear the seat with a dedicated low-travel lift, then accelerate for transit.
        move("lift", src, src[2] + 30, True),
        move("lift", src, 373, True),
        move("carry", dst, 373, True),
        move("lower", dst, dst[2] + 14.25, True),
        move("release", dst, dst[2] + 14.25),
        move("withdraw", dst, 373),
        start,
    ]
    # The V5 home outlet and WPG fingertip use different flange offsets.
    q = motion.solve((223, 113, 167))
    require(np.linalg.norm(motion.k.forward(q)[0][-1] - HOME) < 1e-6, "handshake")
    result = []
    for b in actions:
        refs, gap = sweep(q, start, b)
        stride = round(dt / 0.001)
        idx = np.r_[np.arange(0, len(refs) - 1, stride), len(refs) - 1]
        refs, gap = refs[idx], gap[idx]
        hold = round((0.5 if b.label == "home" else 0.18) / dt)
        vel = np.diff(refs, axis=0) / dt
        require(
            np.all(abs(refs) <= LIMIT) and np.all(abs(vel) <= SPEED + 1e-8),
            "joint_limit",
        )
        require(
            min(gap) >= 0.003
            and max(gap) <= 0.046
            and max(abs(np.diff(gap))) / dt <= 0.025001,
            "jaw_limit",
        )
        result.append((b.label, refs, vel, gap, hold))
        start, q = b, refs[-1]
    require(np.linalg.norm(q - motion.solve((223, 113, 167))) < 1e-6, "return_branch")
    return result


def liquid(samples, volume):
    """Reduced two-axis damped free surface. No CFD or real seal rating inferred."""
    height = volume / AREA
    wave = np.zeros(2)
    rate = np.zeros(2)
    crest = peak = 0.0
    for a, b in zip(samples, samples[1:]):
        dt = b[0] - a[0]
        acc = (b[1] - a[1]) / dt
        g = max(2, 9.81 + acc[2])
        slope = b[2] + acc[:2] / g
        # Engineering stress model, natural frequency bounded for shallow fills.
        omega = sqrt(1.84 * 9810 / RADIUS * np.tanh(1.84 * height / RADIUS))
        rate += dt * (omega**2 * (slope - wave) - 0.36 * omega * rate)
        wave += dt * rate
        crest = max(crest, RADIUS * hypot(*wave))
        peak = max(peak, hypot(*acc[:2]))
    return dict(
        volume_uL=float(volume),
        rise_mm=round(crest, 5),
        clearance_mm=round(DEPTH - height - crest, 5),
        peak_m_s2=round(peak, 5),
    )


class Carriers:
    def __init__(self, seed, dt=0.002):
        self.dt = dt
        self.m = m = cell(seed, dt)
        self.d = d = mj.MjData(m)
        d.qpos[:6] = motion.solve((223, 113, 167))
        d.qpos[6:8] = OPEN / 2000
        self.names = [m.geom(j).name for j in range(m.ngeom)]
        self.last = None
        self.loaded = set()

    def fill(self, i, mg):
        # Update payload inertia at the scale or during an injected leak. Recompute derived constants
        # using a separate MjData so the free bodies and clock are never reset.
        m = self.m
        body = m.body(f"cup{i}").id
        ratio = (TARE + mg) / 1e6 / m.body_mass[body]
        m.body_mass[body] *= ratio
        m.body_inertia[body] *= ratio
        mj.mj_setConst(m, mj.MjData(m))
        self.loaded.add(i)

    def leg(self, i, loaded, volume=0, interrupt=False, leak_mg=0):
        require(loaded == (i in self.loaded), "payload")
        m, d, dt = self.m, self.d, self.dt
        cup = d.body(f"cup{i}")
        dest = OUT[i] if loaded else PAN
        seat = f"seat{i+3 if loaded else 6}"
        src = f"seat{6 if loaded else i}"
        goal = np.array(dest) + [0, 0, 30]
        shell = f"shell{i}"
        fixed = {
            frozenset((f"shell{j}", f"seat{j+3 if j<i else j}"))
            for j in range(3)
            if j != i
        }
        pads = {"left", "right"}
        peak = tilt = height = stable = miss = 0.0
        airborne = False
        start = d.time
        samples = []
        for label, refs, vel, gap, hold in trajectory(i, loaded, dt):
            if self.last is not None:
                require(max(abs(refs[0] - self.last)) < 1e-7, "discontinuity")
            for step in range(len(vel) + hold):
                if leak_mg and label == "carry" and step == len(vel) // 2:
                    self.fill(
                        i, float(m.body(f"cup{i}").mass[0]) * 1e6 - TARE - leak_mg
                    )
                if interrupt and label == "carry" and step == len(vel) // 2:
                    raise Stop("estop")
                j = min(step, len(vel))
                d.qpos[:6] = refs[j]
                d.qvel[:6] = vel[j] if step < len(vel) else 0
                d.ctrl[:] = gap[j]
                mj.mj_step1(m, d)
                d.qfrc_applied[:6] = d.qfrc_bias[:6]
                mj.mj_step2(m, d)
                peak = max(peak, abs(d.actuator_force[0]), abs(d.actuator_force[1]))
                require(peak <= 6.0001, "finger_force")
                touch = set()
                for u, v in d.contact.geom:
                    a, b = self.names[u], self.names[v]
                    if shell in (a, b):
                        touch.add(b if a == shell else a)
                    elif frozenset((a, b)) not in fixed:
                        raise Stop(f"collision-{a}-{b}")
                require(touch <= pads | {src, seat}, "collision")
                if label in ("lift", "carry", "lower"):
                    miss = 0 if pads <= touch else miss + dt
                    require(
                        miss <= 0.01 and 42 < sum(d.qpos[6:8]) * 1000 < 46, "lost_grip"
                    )
                    if not {src, seat} & touch:
                        airborne = True
                    if airborne:
                        require(
                            src not in touch
                            and (seat not in touch or label == "lower"),
                            "early_contact",
                        )
                    height = max(height, cup.xpos[2] * 1000)
                if label == "home":
                    good = (
                        seat in touch
                        and not touch & pads
                        and np.linalg.norm(cup.xpos * 1000 - goal) <= 3
                        and angle(cup) <= 5
                        and np.linalg.norm(cup.cvel[3:]) <= 0.003
                        and np.linalg.norm(cup.cvel[:3]) <= 0.1
                    )
                    stable = stable + dt if good else 0.0
                tilt = max(tilt, degrees(acos(min(1, max(-1, cup.xmat[8])))))
                if step % round(0.01 / dt) == 0:
                    require(
                        not d.warning.number.any() and np.isfinite(d.qpos).all(),
                        "solver",
                    )
                    if loaded:
                        samples.append(
                            (d.time, cup.cvel[3:].copy(), cup.xmat[[2, 5]].copy())
                        )
            if label == "grip":
                require(
                    pads <= touch
                    and all(0.5 < abs(x) <= 6.0001 for x in d.actuator_force),
                    "grip",
                )
            self.last = refs[-1]
        require(stable >= 0.3 and height > 300 and tilt <= 5, "seat_or_tilt")
        return dict(
            dest=seat,
            retained_mg=round(float(m.body(f"cup{i}").mass[0]) * 1e6 - TARE, 6),
            from_s=round(start, 4),
            to_s=round(d.time, 4),
            error_mm=round(float(np.linalg.norm(cup.xpos * 1000 - goal)), 5),
            tilt_deg=round(tilt, 5),
            stable_s=round(stable, 4),
            peak_N=float(peak),
            high_mm=round(float(height), 3),
            **(liquid(samples, volume) if loaded else {}),
        )
