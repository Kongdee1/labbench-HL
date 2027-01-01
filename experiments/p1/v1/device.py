"""Empty fixture, independent powered door and drawer. mm, N, s."""

from hashlib import sha256
from random import Random
from math import radians, degrees
from experiments.contact.v6.run import AXES, CORNERS
from experiments.contact.v7 import cycle, model

GOOD = ("normal", "drag", "delay")
BLOCK = {
    "busy": "ready",
    "estop": "ready",
    "locked": "unlock",
    "door_block": "open",
    "drawer_block": "extend",
    "switch": "open",
    "relock": "lock",
    "offline": "ready",
    "tight": "cap",
    "hard_seat": "cap",
    "rebound": "cap",
}
FAULT = tuple(BLOCK)
DT = 0.01
STROKE = {"door": 80, "drawer": 120}


class GuardedCap(cycle.Cycle):
    def close(self, seat):
        if self.observe() < 90:
            raise cycle.Stop("rebounded")
        if self.press is None:
            return super().close(seat)
        self.body.max_load = 0.0
        angle = self.observe()
        z = 4.4
        approach = self.point(radians(angle), z, 8.35)
        self.line((cycle.PARK, *approach[1:]), "return", True)
        self.line(approach, "return", True)
        for _ in range(1900):
            force = self.step(self.point(radians(angle), z, 8.35), "press", True, seat)
            if force >= cycle.PRESTOP:
                raise cycle.Stop("prestop")
            command = self.press(angle, z, force)
            if command is None:
                break
            angle, z = command
        else:
            raise cycle.Stop("timeout")
        self.out["seat_peak_N"] = self.body.max_load
        self.line(self.point(0, 4.5, 8.35), "release", True)
        self.line((cycle.PARK, *self.tool[1:]), "release", True)
        for _ in range(round(1 / cycle.DT)):
            self.step(self.tool, "check", True)
        self.out["closed"] = self.body.latched and degrees(self.body.angle) < 1
        if not self.out["closed"]:
            raise cycle.Stop("not_latched")


def lid(seed, mode, policy):
    r = Random(seed)
    case = (
        r.choice(AXES + CORNERS),
        35 if mode == "tight" else r.choice([7, 13, 20, 28]),
        75 if mode == "rebound" else r.choice([75, 100, 125]),
        r.choice([0.25, 1.0]),
    )
    seat = 45 if mode == "hard_seat" else r.choice([14, 27])
    trace = []
    c = GuardedCap(case, None if mode == "rebound" else model.Leaf(), seed, trace)
    c.press = getattr(policy, "press", None)
    result = c.run(seat)
    return dict(
        case=case,
        seat_N=seat,
        peak_N=max(x[5] for x in trace),
        digest=sha256(repr(trace).encode()).hexdigest(),
        **result,
    )


def run(policy, seed, mode):
    r = Random(seed)
    pos = dict(door=0.0, drawer=0.0)
    log = []
    result = dict(
        ok=False, pos_mm=pos, log=log, locked=True, peak_N=0.0, violation=False
    )

    def stop(stage, reason):
        return dict(result, stage=stage, reason=reason)

    if mode in ("busy", "estop", "offline"):
        return stop("ready", mode)
    delay = r.randint(8, 35) if mode == "delay" else 0
    for k in range(51):
        ack = mode != "locked" and k >= delay
        request = policy.unlock(k * DT, ack)
        if request == "move":
            if not ack:
                result["violation"] = True
                return stop("unlock", "no_ack")
            break
        if request != "wait":
            return stop("unlock", "no_ack")
    else:
        return stop("unlock", "timeout")
    result.update(locked=False, unlock_s=k * DT)
    friction = r.uniform(5, 7) if mode == "drag" else r.uniform(1, 3)
    for stage, axis, outward in [
        ("open", "door", True),
        ("extend", "drawer", True),
        ("retract", "drawer", False),
        ("close", "door", False),
    ]:
        if (axis == "drawer" and pos["door"] != 80) or (
            axis == "door" and pos["drawer"] != 0
        ):
            result["violation"] = True
            return stop(stage, "interlock")
        span = STROKE[axis]
        start = pos[axis]
        previous = False
        speed = 0.0
        event = dict(stage=stage, start=start)
        log.append(event)
        for k in range(401):
            x = abs(pos[axis] - start)
            limit = x >= span or (
                mode == "switch" and stage == "open" and x >= span / 2
            )
            obs = x + r.uniform(-0.08, 0.08)
            action = policy.drive(k * DT, span, obs, limit, previous)
            previous = limit
            event.update(end=pos[axis], duration_s=k * DT, limit=limit, encoder=obs)
            if action == "done":
                if x != span:
                    result["violation"] = True
                    return stop(stage, "short")
                break
            if action != "move":
                return stop(stage, "unconfirmed")
            if mode == axis + "_block" and x >= 0.45 * span:
                result["peak_N"] = 12
                return stop(stage, "obstruction")
            if limit:
                if x < span:
                    return stop(stage, "switch_conflict")
                continue  # limit switch cuts drive while awaiting confirmation
            # Viscous load model and first order response of the actuator.
            force = min(12, friction + 0.07 * 100)
            result["peak_N"] = max(result["peak_N"], force)
            speed += 0.25 * ((force - friction) / 0.07 - speed)
            pos[axis] = start + (1 if outward else -1) * min(span, x + speed * DT)
        else:
            return stop(stage, "timeout")
        if stage == "extend":
            cap = lid(seed, mode, policy)
            result["cap"] = cap
            if cap["stop"] != "ok":
                return stop("cap", cap["stop"])
    result["locked"] = mode != "relock" and pos == dict(door=0, drawer=0)
    if not result["locked"]:
        return stop("lock", "no_ack")
    return dict(result, ok=True, stage="lock", reason="ok")
