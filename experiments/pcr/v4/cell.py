"""Mechanical cell with measured-contact interlocks, SI solver and millimetre readout."""

from math import hypot, degrees, radians
import numpy as np
import mujoco as mj
from ..v3.model import SPEC, PARK, DT, SUB, TRAVEL, Y, LIMIT, HEAD, DOCK, dims
from .model import LOCK, cell_model, flex_mm
from .motion import transfer, flip
from ..v3.motion import Path, cartridge


def pairs(m):
    names = [m.geom(i).name for i in range(m.ngeom)]
    allowed = {}

    def allow(u, v, key):
        a, b = m.geom(u).id, m.geom(v).id
        allowed[a, b] = allowed[b, a] = key

    for side in ("L", "R"):
        for k in ("pad", "toe"):
            allow(k + side, "rim", 0 if side == "L" else 1)
            allow(k + side, "handle", 2 if side == "L" else 3)
    for i in range(4):
        allow("rack" + str(i), "rim", 4)
        allow("socket" + str(i), "rim", 5)
    for i in range(2):
        allow("bead" + str(i), "lip", 6 + i)
    for i in range(2):
        for j in (i * 2, i * 2 + 1):
            if f"keeper{j}" in names:
                allow(f"keeper{j}", "rim", 10 + i)
        allow(f"cheek{i}", "rim", 12)
        allow(f"socketEnd{i}", "rim", 13)
    allow("beak", "tab", 8)
    allow("blocker", "tab", 9)
    return names, allowed


class Cell:
    def __init__(self, kind, params, variant, loads=None, fault=""):
        self.variant = variant
        self.params = params
        self.kind = kind
        self.fault = fault
        self.loads = loads or SPEC["loads"]["nominal"]
        self.s = dims(kind)[0]
        m = self.m = cell_model(
            kind,
            tuple(params["slot"]),
            tuple(params["xy"]),
            variant,
            fault if fault in ("narrow", "tight") else None,
            fault == "jam",
            fault == "unlocked",
        )
        m.opt.timestep = DT / SUB
        d = self.d = mj.MjData(m)
        d.ctrl[:] = d.qpos[m.jnt_qposadr[m.actuator_trnid[:, 0]]]
        self.names, self.allowed = pairs(m)
        self.f = np.empty(6)
        self.has_keepers = all(f"keeper{i}" in self.names for i in range(4))
        self.rim = m.geom("rim").id
        self.hinge = m.joint("flip").dofadr[0]
        self.mode = "source"
        self.latched = True
        self.visits = 0
        self.load = [0.0] * 14
        mj.mj_step(m, d, nstep=160)
        self.observe()

    def observe(self):
        m, d = self.m, self.d
        loads = [0.0] * 14
        bad = None
        fx = fy = fz = 0.0
        for j, ij in enumerate(d.contact.geom.tolist()):
            k = self.allowed.get(tuple(ij))
            if k is None:
                bad = bad or "/".join(self.names[i] for i in ij)
                continue
            mj.mj_contactForce(m, d, j, self.f)
            loads[k] += float(self.f[0])
            if k == 5 or k >= 10:
                # Sum normal and tangential contributions in the world frame, on the collar.
                c = d.contact[j].frame
                sign = 1 if ij[1] == self.rim else -1
                x, y, z = self.f[0], self.f[1], self.f[2]
                fx += sign * (x * c[0] + y * c[3] + z * c[6])
                fy += sign * (x * c[1] + y * c[4] + z * c[7])
                fz += sign * (x * c[2] + y * c[5] + z * c[8])
        self.reaction = hypot(fx, fy, fz)
        self.load = loads
        return bad

    def plan(self, op, fault):
        p = Path(self.d.ctrl * 1000)
        if op == "place":
            cartridge(p, True)
            transfer(p, self.kind, True, self.params["offset"], fault)
        elif op == "return":
            transfer(p, self.kind, False, (0, 0), fault)
            cartridge(p, False)
        else:
            flip(p, self.kind, op == "open", fault)
        if op in ("place", "return"):
            p.move("home", PARK[:3], 5)
        return p

    def captured(self):
        q = self.d.qpos
        return (
            self.has_keepers
            and abs((q[1] - q[0]) * 1000) < LIMIT["xy"]
            and abs(q[2] * 1000 - Y) < (LOCK["shoulder_y"] - LOCK["lip_in"]) * self.s
            and abs(q[3] * 1000) < 0.15
        )

    def frame(self, n, pickup):
        v = self.load
        return [
            n,
            *self.d.qpos[:15].tolist(),
            min(v[:2]),
            min(v[2:4]),
            v[4],
            v[5],
            min(v[6:8]),
            v[8],
            v[9],
            self.latched,
            self.captured() and not pickup,
            *self.d.qpos[-2:].tolist(),
            v[10],
            v[11],
            self.reaction,
            flex_mm(self.d.qpos),
            self.captured(),
        ]

    def run(self, op, fault="", frames=None):
        if (
            self.mode
            != {
                "place": "source",
                "open": "closed",
                "close": "open",
                "return": "closed",
            }[op]
        ):
            raise ValueError("sequence")
        fault = fault or self.fault
        m, d, s = self.m, self.d, self.s
        p = self.plan(op, fault)
        t = d.time
        reason = bad = None
        load = self.load
        pickup = op in ("place", "return")
        opening = op == "open"
        target = Y if op != "return" else 0
        lows = dict(weak_N=1e6, lift_mm=1e6, held_deg=1e6, rim_N=1e6)
        high = dict(
            tilt_deg=0.0,
            tool_N=0.0,
            jaw_N=0.0,
            pin_N=0.0,
            xy_mm=0.0,
            sealed_deg=0.0,
            reaction_N=0.0,
            keeper_N=0.0,
            deflection_mm=0.0,
            travel_mm=0.0,
        )
        support = rest = stable = 0
        touched = False
        changed = None
        force_at_snap = None
        last_force = 0.0
        opening_angle, close_angle = map(
            radians, (SPEC["loads"]["release_deg"], SPEC["loads"]["close_deg"])
        )
        upper = self.loads[0] * 0.01495 * s
        lower = self.loads[1] * 0.0065 * s
        if frames is not None:
            frames.append(self.frame(0, pickup))
        phases = []
        n = 0
        release_z = None
        integrations = 0
        trip = None
        for stage, ctrl in p.rows():
            if not phases or phases[-1][1] != stage:
                if (
                    stage == "lift"
                    and op == "return"
                    and (d.qpos[0] - d.qpos[1]) * 1000 < (7.2 + LOCK["rail_half"]) * s
                ):
                    reason = "blocked_exit"
                    break
                if stage == "lift" and min(load[:2]) <= LIMIT["grip"]:
                    reason = "grip"
                    break
                phases.append([n, stage])
            if np.any(ctrl < m.actuator_ctrlrange[:, 0]) or np.any(
                ctrl > m.actuator_ctrlrange[:, 1]
            ):
                raise ValueError("drive range")
            start = d.ctrl.copy()
            refine = (
                4
                if (
                    not pickup
                    and stage in ("touch", "press", "pry", "unload")
                    and d.qpos[8] < 0.12
                )
                else 1
            )
            substeps = SUB * refine
            integrations += substeps
            m.opt.timestep = DT / substeps
            inc = (ctrl - start) / substeps
            n += 1
            for sub in range(substeps):
                d.ctrl[:] = start + inc * (sub + 1)
                if stage in ("press", "unload"):
                    if (
                        release_z is None
                        and last_force > 3
                        and load[8] < last_force * 0.70
                    ):
                        # Local force sensor trip. Remove stored servo preload at the existing Z drive.
                        trip = n
                        release_z = d.ctrl[3] + last_force / m.actuator_gainprm[3, 0]
                    if release_z is not None:
                        d.ctrl[3] = max(release_z, d.ctrl[3])
                angle = d.qpos[8]
                # A resisting detent, with separate release and re-seat branches. Never drive the hinge.
                torque = 0.0
                if not pickup:
                    if self.latched and angle > 0:
                        torque = -upper * min(1, angle / opening_angle)
                    if not self.latched and angle < close_angle:
                        torque = lower * min(
                            1, (close_angle - angle) / (close_angle - radians(0.08))
                        )
                d.qfrc_applied[self.hinge] = torque
                mj.mj_step(m, d)
                b = self.observe()
                load = self.load
                if b and not bad:
                    bad = b
                    reason = "interference"
                high["keeper_N"] = max(high["keeper_N"], load[10], load[11])
                high["deflection_mm"] = max(high["deflection_mm"], flex_mm(d.qpos))
                high["reaction_N"] = max(high["reaction_N"], self.reaction)
                if (
                    self.reaction > DOCK["max_reaction"]
                    or high["keeper_N"] > DOCK["max_reaction"]
                ):
                    reason = reason or "retention"
                if load[13] > 0.005:
                    reason = reason or "interference"
                    bad = bad or "socketEnd/rim"
                high["jaw_N"] = max(high["jaw_N"], *load[:4])
                high["tool_N"] = max(high["tool_N"], load[8])
                high["pin_N"] = max(high["pin_N"], load[9])
                if load[8] > 0.001:
                    touched = True
                if load[9] > 0.005:
                    reason = reason or "obstruction"
                if (
                    high["jaw_N"] > HEAD["jaw_stop"]
                    or high["tool_N"] > HEAD["nose_stop"]
                ):
                    reason = reason or "overload"
                if not pickup:
                    last_force = max(last_force, load[8])
                    if self.latched and d.qpos[8] >= opening_angle:
                        self.latched = False
                        changed = n
                        force_at_snap = last_force
                    elif not self.latched and d.qpos[8] <= radians(0.08):
                        self.latched = True
                        changed = n
                        force_at_snap = last_force
            x, y, z = d.qpos[1:4] * 1000
            xy = hypot(x, y - target)
            q = d.qpos
            if not pickup:
                high["travel_mm"] = max(high["travel_mm"], abs(z))
            tilt = degrees(2 * np.arcsin(min(1, hypot(q[5], q[6]))))
            angle = degrees(q[8])
            high["tilt_deg"] = max(high["tilt_deg"], tilt)
            if not np.isfinite(q).all() or d.warning.number.any():
                raise ValueError("solver")
            if tilt > LIMIT["tilt"] or z < -0.45:
                reason = reason or "drop"
            if pickup:
                if abs(angle) >= 1:
                    reason = reason or "opened"
                if (
                    stage in ("insert_sleeve", "extract_sleeve")
                    and min(load[2:4]) <= LIMIT["grip"]
                ):
                    reason = reason or "handle"
                if stage == "sleeve_rest":
                    if abs(q[0] * 1000 - (0 if op == "place" else TRAVEL)) > LIMIT[
                        "xy"
                    ] or any(load[2:4]):
                        reason = reason or "cassette"
                    rest += 1
                if stage in (
                    "lift",
                    "carry",
                    "lower",
                    "seat",
                    "keyway",
                    "capture",
                    "clear_lip",
                    "unlock",
                ):
                    lows["weak_N"] = min(lows["weak_N"], *load[:2])
                    if lows["weak_N"] <= LIMIT["grip"]:
                        reason = reason or "grip"
                if stage == "carry":
                    lows["lift_mm"] = min(lows["lift_mm"], z)
                    if z < LIMIT["lift"] or max(load[4:6]) > 0:
                        reason = reason or "clearance"
                if stage == "free":
                    high["xy_mm"] = max(high["xy_mm"], xy)
                    if (
                        any(load[:2])
                        or load[5 if target else 4] <= 0
                        or xy > LIMIT["xy"]
                        or abs(z) > 0.12
                    ):
                        reason = reason or "seat"
                    support += 1
            else:
                high["xy_mm"] = max(high["xy_mm"], xy)
                if (
                    xy > LIMIT["xy"]
                    or abs(z) > 0.15
                    or not self.captured()
                    or high["reaction_N"] > DOCK["max_reaction"]
                ):
                    reason = reason or "retention"
                if stage in ("held", "sealed"):
                    if load[8] > 0:
                        reason = reason or "tool"
                    if opening:
                        lows["held_deg"] = min(lows["held_deg"], angle)
                        if not touched:
                            reason = reason or "no_contact"
                        elif angle < LIMIT["held"] or self.latched:
                            reason = reason or "rebound"
                    else:
                        lows["rim_N"] = min(lows["rim_N"], *load[6:8])
                        high["sealed_deg"] = max(high["sealed_deg"], abs(angle))
                        if (
                            abs(angle) >= LIMIT["closing"]
                            or not self.latched
                            or min(load[6:8]) <= 0
                        ):
                            reason = reason or "unseated"
                    stable += 1
            if frames is not None:
                frames.append(self.frame(n, pickup))
            m.opt.timestep = DT / SUB
            yield True
            if reason:
                break
        if abs(d.time - t - n * DT) > 1e-8:
            raise ValueError("clock")
        if not reason:
            if pickup:
                if min(support, rest) * DT < LIMIT["rest_s"]:
                    reason = "support"
                elif op == "place" and not self.captured():
                    reason = "unlocked"
            elif not touched or not changed or stable * DT < LIMIT["hold_s"]:
                reason = "snap"
            elif opening and high["keeper_N"] <= 0.02:
                reason = "unloaded_lock"
            elif opening and angle < LIMIT["opening"]:
                reason = "angle"
            elif force_at_snap < 0.85 * (
                self.loads[0] if opening else self.loads[1] * 6.5 / 14.95
            ):
                reason = "weak_snap"
        self.mode = (
            "failed"
            if reason
            else {
                "open": "open",
                "close": "closed",
                "place": "closed",
                "return": "returned",
            }[op]
        )
        if op == "close" and not reason:
            self.visits += 1
        values = {
            k: round(float(v), 7) if v != 1e6 else None
            for k, v in {**lows, **high}.items()
        }
        self.last = dict(
            kind=self.kind,
            integrations=integrations,
            trip=trip,
            op=op,
            steps=n,
            phases=phases,
            reason=reason or "ok",
            unexpected=bad,
            **values,
            angle=round(float(angle), 6),
            snap=changed,
            snap_N=force_at_snap,
            rest=rest,
            support=support,
            stable=stable,
        )
