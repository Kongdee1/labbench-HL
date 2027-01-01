"""Contact interlocks for the empty insert. Never constrain a free part to a trajectory."""

from math import degrees, hypot, asin, isfinite
from random import Random
import numpy as np
import mujoco as mj
from .model import LIMIT, TO, DT, SUB, build
from .motion import commands


def perturb(seed, name):
    """Independent fixture stream; leave all v1 draws intact."""
    rng = Random(f"{seed}/fixture/{name}")
    return dict(
        bias=[round(rng.uniform(-0.07, 0.07), 5) for _ in range(2)],
        pickup=[round(rng.uniform(-0.035, 0.035), 5) for _ in range(2)],
        friction=rng.choice((0.78, 0.88, 0.95)),
    )


def contacts(m):
    table = {}

    def add(a, b, k):
        u, v = m.geom(a).id, m.geom(b).id
        table[u, v] = table[v, u] = k

    for i, end in enumerate(("L", "R")):
        for j in range(4):
            add("pad" + end + str(j), "barrel", i)
        add("clamp" + end, "collar", 2 + i)
        add("bead" + end, "lip", 4 + i)
        for place, n in (("source", 6), ("target", 7)):
            for suffix in (end, "Wall" + end):
                add(place + suffix, "collar", n)
    add("roller", "tab", 8)
    add("shim", "tab", 9)
    return table


def readings(load):
    return min(load[:2]), min(load[2:4]), min(load[4:6]), load[7], load[8], load[9]


def frame(tick, state, load, bad):
    """2 ms archive: tick, 19 generalized positions, six readings and force/velocity checks."""
    return [
        tick,
        *state.qpos.tolist(),
        *readings(load),
        max(load[:2]),
        max(load[2:4]),
        max(load[4:6]),
        load[6],
        np.linalg.norm(state.qvel[:6]),
        int(bool(bad)),
    ]


class Cell:
    def __init__(self, kind, params):
        self.kind = kind
        self.params = params
        m = self.m = build(kind, params["friction"])
        d = self.d = mj.MjData(m)
        self.pairs = contacts(m)
        self.buf = np.empty(6)
        self.ids = {}
        # Only the initial placement is set, before gravity settles the empty tube.
        d.qpos[:2] += np.array(params["pickup"]) * 0.001
        d.ctrl[:] = d.qpos[m.jnt_qposadr[m.actuator_trnid[:, 0]]]
        mj.mj_step(m, d, nstep=100)
        self.mode = "source"

    def observe(self):
        """Read every normal contact. Sum points on each physical pad before limiting."""
        d = self.d
        load = [0.0] * 10
        bad = None
        for i, pair in enumerate(d.contact.geom.tolist()):
            k = self.pairs.get(tuple(pair))
            if k is None:
                bad = "/".join(self.m.geom(j).name for j in pair)
            else:
                mj.mj_contactForce(self.m, d, i, self.buf)
                load[k] += float(self.buf[0])
        if (
            max(load[:2]) > LIMIT["jaw_N"]
            or max(load[2:4]) > LIMIT["retainer_N"]
            or load[8] > LIMIT["probe_N"]
        ):
            bad = bad or "force"
        if not isfinite(sum(load)) or not np.isfinite(d.qpos).all():
            raise ValueError("nonfinite")
        return load, bad

    def run(self, op, fault="", frames=None):
        """Consume one generator tick per 2 ms. One solver state is reused for every visit."""
        if self.mode != {"place": "source", "open": "closed", "close": "open"}[op]:
            raise ValueError("unconfirmed predecessor")
        d = self.d
        log = dict(
            op=op,
            kind=self.kind,
            steps=0,
            phases=[],
            peak_jaw=0.0,
            peak_clamp=0.0,
            peak_tool=0.0,
            peak_stop=0.0,
            peak_tilt=0.0,
            contact_ticks=0,
            stable=0,
            free=0,
            min_grip=None,
            carry_z=None,
            free_xy=None,
            held_min=None,
            sealed_max=None,
            rim_min=None,
            unexpected=None,
        )
        prev = None
        reason = None
        start = d.time
        load, _ = self.observe()
        jaw, keep, rim, seat, probe, stop = readings(load)
        q = d.qpos
        if frames is not None:
            frames.append(frame(0, d, load, None))
        for stage, axes, values in commands(self.kind, op, self.params["bias"], fault):
            if stage == "lift" and prev == "grasp" and jaw <= LIMIT["grip_min_N"]:
                reason = "grip"
                break
            if axes:
                if axes not in self.ids:
                    self.ids[axes] = np.array([self.m.actuator(k).id for k in axes])
                ids = self.ids[axes]
                target = values * 0.001
                limits = self.m.actuator_ctrlrange[ids]
                if np.any(target < limits[:, 0]) or np.any(target > limits[:, 1]):
                    raise ValueError("command limit")
                d.ctrl[ids] = target
            log["steps"] += 1
            n = log["steps"]
            edge = stage != prev
            if edge:
                log["phases"].append([n - 1, stage])
                prev = stage
            mj.mj_step(self.m, d, nstep=SUB)
            load, bad = self.observe()
            jaw, keep, rim, seat, probe, stop = readings(load)
            q = d.qpos
            x, y, z = q[0] * 1000, q[1] * 1000, q[2] * 1000
            tilt = degrees(2 * asin(min(1, hypot(q[4], q[5]))))
            angle = degrees(q[7])
            xy = hypot(x - TO[0], y - TO[1])
            log["peak_jaw"] = max(log["peak_jaw"], *load[:2])
            log["peak_clamp"] = max(log["peak_clamp"], *load[2:4])
            log["peak_tilt"] = max(log["peak_tilt"], tilt)
            log["peak_tool"] = max(log["peak_tool"], probe)
            log["peak_stop"] = max(log["peak_stop"], stop)
            if stage in ("press", "pry") and probe > 0.001:
                log["contact_ticks"] += 1
            if bad:
                log["unexpected"] = bad
                reason = "interference"
            elif stop > 0.005:
                reason = "obstruction"
            elif tilt > LIMIT["tilt_deg"] or z < -0.35:
                reason = "tilt_or_drop"
            elif op == "place":
                if abs(angle) >= LIMIT["closed_deg"]:
                    reason = "accidental_open"
                if stage in ("lift", "carry", "lower", "seat"):
                    log["min_grip"] = (
                        jaw if log["min_grip"] is None else min(log["min_grip"], jaw)
                    )
                    if jaw <= LIMIT["grip_min_N"]:
                        reason = "grip"
                if stage == "carry":
                    log["carry_z"] = (
                        z if log["carry_z"] is None else min(log["carry_z"], z)
                    )
                    if z < LIMIT["lift_mm"] or seat > 0 or load[6] > 0:
                        reason = "clearance"
                if stage == "free":
                    log["free_xy"] = max(log["free_xy"] or 0, xy)
                    if (
                        seat <= 0
                        or xy > LIMIT["xy_mm"]
                        or abs(z) > 0.1
                        or any(load[:4])
                        or np.linalg.norm(d.qvel[:6]) > 0.01
                    ):
                        reason = "seat"
                    else:
                        log["free"] += 1
                if stage == "located":
                    if (
                        keep <= 0
                        or any(load[:2])
                        or xy > LIMIT["xy_mm"]
                        or abs(z) > 0.1
                        or rim <= 0
                    ):
                        reason = "position"
                    else:
                        log["stable"] += 1
            else:
                if keep <= 0 or xy > LIMIT["xy_mm"] or abs(z) > 0.15 or any(load[:2]):
                    reason = "retention"
                if stage in ("held", "sealed"):
                    if probe > 0:
                        reason = "tool"
                    if stage == "held":
                        log["held_min"] = (
                            angle
                            if log["held_min"] is None
                            else min(log["held_min"], angle)
                        )
                        if angle < LIMIT["held_deg"] or max(load[4:6]) > 0:
                            reason = "rebound"
                    else:
                        log["sealed_max"] = max(log["sealed_max"] or 0, abs(angle))
                        log["rim_min"] = (
                            rim if log["rim_min"] is None else min(log["rim_min"], rim)
                        )
                        if abs(angle) >= LIMIT["closed_deg"] or rim <= 0 or stop > 0:
                            reason = "unseated"
                    if not reason:
                        log["stable"] += 1
            if frames is not None:
                frames.append(frame(n, d, load, bad))
            yield True
            if reason:
                break
        if abs((d.time - start) - n * DT) > 1e-8:
            raise ValueError("clock")
        if not reason:
            if op == "place":
                if (
                    not log["carry_z"]
                    or min(log["free"], log["stable"]) * DT < LIMIT["stable_s"]
                ):
                    reason = "placement"
            elif not log["contact_ticks"] or log["stable"] * DT < LIMIT["hold_s"]:
                reason = "contact"
            elif op == "open" and angle < LIMIT["open_deg"]:
                reason = "angle"
        self.mode = "failed" if reason else "open" if op == "open" else "closed"
        log.update(reason=reason or "ok", angle=angle, xy=xy, z=z)
        self.last = {
            k: round(float(v), 7) if isinstance(v, float) else v for k, v in log.items()
        }
