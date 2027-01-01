"""Offline load-frame witnesses and frequency response of the unchanged four-axis head."""

from math import degrees, pi, exp
import numpy as np
import mujoco as mj
from ..v3.model import setup, PARK, STEP, SUB, HEAD, tostring
from ..v3.cell import fixture
from ..v5.model import head, SPEC, flex_mm
from ..v5.strength import Gauge
from ..v5.utility import tools
from .model import DRIVE, AXES, initialize, filters
from .cell import Cell


def crossing(freq, gain):
    """First descending -3 dB crossing relative to the lowest-frequency sample."""
    if (
        len(gain) != len(freq)
        or len(gain) < 2
        or not np.isfinite([freq, gain]).all()
        or min(freq) <= 0
        or min(gain) < 0
        or gain[0] == 0
        or np.any(np.diff(freq) <= 0)
    ):
        raise ValueError("response samples")
    threshold = gain[0] / np.sqrt(2)
    for i, b in enumerate(gain[1:]):
        a = gain[i]
        if b <= threshold < a:
            return round(
                float(freq[i] + (freq[i + 1] - freq[i]) * (a - threshold) / (a - b)), 4
            )
    return None


def measure(t, cmd_mm, actual_mm, hz):
    """Fit sin, cos and bias on synchronized SI-time samples. Same interface for bench CSVs."""
    t, cmd_mm, actual_mm = map(np.asarray, (t, cmd_mm, actual_mm))
    if (
        not np.isfinite([t, cmd_mm, actual_mm]).all()
        or hz <= 0
        or not np.isfinite(hz)
        or len(t) < 12
        or t[-1] - t[0] < 1.95 / hz
        or min(np.diff(t)) <= 0
        or max(np.diff(t)) > 0.2 / hz
    ):
        raise ValueError("time series")
    a = 2 * pi * hz * t
    basis = np.column_stack([np.sin(a), np.cos(a), np.ones_like(a)])
    values = np.column_stack([cmd_mm, actual_mm])
    coeff = np.linalg.lstsq(basis, values, rcond=None)[0]
    source, result = coeff[0] + 1j * coeff[1]
    if abs(source) < 1e-5:
        raise ValueError("no excitation")
    ratio = result / source
    return dict(
        gain=float(abs(ratio)),
        phase_deg=float(np.angle(ratio, deg=True)),
        residual_mm=float(np.sqrt(np.mean((values - basis @ coeff)[:, 1] ** 2))),
    )


def response(variant, pole):
    root, w, a, eq = setup("Unloaded response")
    head(w, a, eq, PARK, variant)
    filters(a, pole)
    m = mj.MjModel.from_xml_string(tostring(root, encoding="unicode"))
    rows = []
    for key in [*AXES, "press"]:
        i = m.actuator("z" if key == "press" else key).id
        if key == "press":
            m.actuator_biasprm[i, 2] = -SPEC["press"]["damping_Ns_m"]
        addr = m.jnt_qposadr[m.actuator_trnid[i, 0]]
        group = []
        for hz in DRIVE["sine_hz"]:
            d = initialize(m)
            centre = d.ctrl[i]
            mj.mj_step(m, d, nstep=800)
            samples = []
            times = STEP * np.arange(round((0.2 + 3 / hz) / STEP))
            for t, u in zip(
                times, DRIVE["amplitude_mm"] * np.sin(2 * pi * hz * times), strict=True
            ):
                d.ctrl[i] = centre + u / 1000
                mj.mj_step(m, d)
                if t >= 0.2:
                    samples.append(
                        (t, u, (d.qpos[addr] - centre) * 1000, d.actuator_force[i])
                    )
            t, u, x, f = np.asarray(samples).T
            if d.warning.number.any():
                raise ValueError("solver")
            group.append(
                dict(
                    variant=variant,
                    pole_hz=pole,
                    axis=key,
                    frequency_hz=hz,
                    **measure(t, u, x, hz),
                    peak_N=float(max(abs(f))),
                    saturated=bool(max(abs(f)) >= m.actuator_forcerange[i, 1] - 1e-7),
                )
            )
        cut = crossing(DRIVE["sine_hz"], [r["gain"] for r in group])
        rows.extend(dict(r, bandwidth_hz=cut) for r in group)
    return rows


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


def utility(task, variant, shift=0):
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

    # The frozen generic rigs return compiled models. Apply the identical exact
    # filter to their four head setpoints here, leaving the test turntable alone.
    idx = [m.actuator(name).id for name in AXES]
    memory = d.ctrl[idx].copy()
    alpha = 1 - exp(-STEP * 2 * pi * DRIVE["pole_hz"])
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
            command = d.ctrl[idx].copy()
            d.ctrl[idx] = memory
            mj.mj_step(m, d)
            memory += (command - memory) * alpha
            d.ctrl[idx] = command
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
