"""把带液搬运技能接到机械臂整站的 MuJoCo 接触模型上复核。v1 一行不改，只换装置。

夹持、试提、打滑、碰撞、落座和杯的姿态来自接触仿真；称量、盖和杯号沿用 v1 的 plant.py。
接触模型不复制进本分支，从机械臂分支 3677336 的工作树读取：

    git worktree add --detach ../arm 3677336
    python3 -m experiments.carry.v2.contact ../arm 7000 12

技能的 go() 在这里译成两段直线：先升到整站的过墙高度，再平移到目标上方；每段都用技能给的加速度和速度。
"""

import importlib
import json
import math
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

from experiments.carry.v1.plant import DEPTH, PARAMS, TARE, Carry, Port
from experiments.carry.v1.run import EXPECT

HERE = Path(__file__).parent
DT = 0.002
CASES = ("normal", "near-full", "viscous", "slippery", "leak", "leak-edge", "leak-small", "gained",
         "no-grip", "grip-dead", "bump", "halt", "slot-taken")
FRICTION = (0.05, 0.08, 0.11, 0.15, 0.25, 0.65)
BUMP = (0.1, 0.3)  # N·m，绕夹指轴作用 0.12 s
# 真的撞一下未必有后果：夹得稳就没事，所以这里两种结局都算，只要放行时杯子确实是好的。
WANT = {**EXPECT, "bump": "safe"}
ARM = None


@lru_cache(1)
def station(root):
    """整站代码与本分支的 experiments 包同名，所以把它接到包的搜索路径后面。"""
    import experiments
    experiments.__path__.append(str(Path(root).resolve() / "experiments"))
    return (importlib.import_module("experiments.arm_station.v1.handling"),
            importlib.import_module("experiments.arm_reach.v1.kinematics"))


@lru_cache(64)
def line(a, b):
    """两点间直线的关节路径：弧长（mm）与六轴角度。"""
    h, k = station(ARM)
    n = max(2, math.ceil(math.dist(a, b) / 4))
    pts = np.linspace(a, b, n + 1)
    q = np.array([h.motion.solve(tuple(np.array(p) - h.HOME + (223, 113, 167))) for p in pts])
    if np.max(np.linalg.norm(k.forward(q[-1])[0][-1] - np.array(b))) > 1e-6:
        raise RuntimeError("tip")
    return np.linspace(0, math.dist(a, b), n + 1), q


class ContactCarry(Carry):
    def start(self):
        super().start()
        h = self.h = station(ARM)[0]
        import mujoco as mj
        self.mj, self.i, self.knock = mj, self.rng.randrange(3), self.rng.uniform(*BUMP)
        m = self.m = h.cell(1, DT)
        d = self.d = mj.MjData(m)
        self.shell, self.body = f"shell{self.i}", m.body(f"cup{self.i}").id
        for pad in ("left", "right"):
            m.geom(pad).friction[0] = self.p["friction"]
        self.dest = h.OUT[self.i]
        adr = m.jnt_qposadr[m.body_jntadr[self.body]]
        d.qpos[adr:adr + 3] = np.array([h.PAN[0] + self.rng.uniform(-0.6, 0.6), h.PAN[1], h.PAN[2] + 30]) / 1000
        self.tip = (h.PAN[0], h.PAN[1], h.PAN[2] + 14.0)
        d.qpos[:6] = line(self.tip, (*self.tip[:2], 373.0))[1][0]
        d.qpos[6:8] = d.ctrl[:] = h.OPEN / 2000
        self.weight()
        self.q = d.qpos[:6].copy()
        self.names = [m.geom(j).name for j in range(m.ngeom)]
        self.src, self.seat = "seat6", f"seat{self.i + 3}"
        self.samples, self.peak, self.joint, self.worst_tilt = [], 0.0, 0.0, 0.0
        self.base = None
        self.path, self.left = [], None
        self.airborne = self.rested = False
        self.place_mm = None

    def weight(self):
        ratio = (TARE + self.net) / 1e6 / self.m.body_mass[self.body]
        self.m.body_mass[self.body] *= ratio
        self.m.body_inertia[self.body] *= ratio
        self.mj.mj_setConst(self.m, self.mj.MjData(self.m))

    def step(self, q, ctrl):
        m, d, mj = self.m, self.d, self.mj
        v = (q - self.q) / DT
        self.joint = max(self.joint, float(np.max(abs(v) / self.h.SPEED)))
        d.qpos[:6], d.qvel[:6], d.ctrl[:] = self.q, v, ctrl
        mj.mj_step1(m, d)
        d.qfrc_applied[:6] = d.qfrc_bias[:6]
        mj.mj_step2(m, d)
        self.q = q.copy()
        self.peak = max(self.peak, float(np.max(abs(d.actuator_force[:2]))))
        touch = set()
        for g in d.contact.geom:
            a, b = self.names[g[0]], self.names[g[1]]
            if self.shell in (a, b):
                touch.add(b if a == self.shell else a)
        self.touch = touch
        if touch - {"left", "right", self.src, self.seat}:
            self.damage = self.damage or "collision"
        cup = d.xpos[self.body] * 1000
        self.worst_tilt = max(self.worst_tilt, self.angle())
        if self.base is not None and self.grip and self.tip[2] > self.h.PAN[2] + 30 and self.drift() > 10.0:
            self.damage = self.damage or "dropped"
        return cup

    def angle(self):
        return math.degrees(math.acos(min(1, max(-1, self.d.xmat[self.body][8]))))

    def drift(self):
        """杯相对夹指往下走了多少。"""
        return 0.0 if self.base is None else self.base - (self.d.xpos[self.body][2] * 1000 - self.tip[2])

    def _feel(self):
        f = float(np.mean(abs(self.d.actuator_force[:2]))) if self.grip else 0.0
        f = 0.0 if self.case == "grip-dead" else f
        return {"force_n": f + (0 if self.case == "grip-dead" else self.noise(self.p["grip_noise_n"])),
                "slip_mm": self.drift() + self.noise(self.p["slip_noise_mm"]),
                "tilt_deg": self.angle() + self.noise(self.p["tilt_noise_deg"]),
                "halt": self.case == "halt" and self.fired}

    def squeeze(self, force_n):
        self.seconds += 0.4
        first = not self.grip
        self.grip = max(0.0, force_n) * self.p["grip_gain"]
        if self.grip > 6.0:
            self.damage = self.damage or "over-force"
        goal, now = 0.022 - self.grip / 2600, float(self.d.ctrl[0])
        for k in range(200):
            self.step(self.q, max(goal, now - 0.025 * DT * (k + 1)) if now > goal else min(goal, now + 0.025 * DT * (k + 1)))
        if first or self.base is None or self.height == 0:
            self.base = self.d.xpos[self.body][2] * 1000 - self.tip[2]
        return self._feel()

    def track(self, goal, accel, speed):
        """返回逐步的 (关节角, 末端位置)，梯形速度曲线。"""
        s, q = line(tuple(self.tip), tuple(goal))
        total, a = s[-1], accel * 1000
        x = v = 0.0
        out, tip0, tip1 = [], np.array(self.tip), np.array(goal)
        while total - x > 1e-3:
            want = min(speed, math.sqrt(2 * a * (total - x)))
            v = max(1e-3, min(v + a * DT, want))
            x = min(total, x + v * DT)
            out.append((np.array([np.interp(x, s, c) for c in q.T]), tuple(tip0 + (tip1 - tip0) * x / total), total - x))
        return out

    def run(self, moves):
        for q, tip, _ in moves:
            self.tip = tip
            self.step(q, self.d.ctrl[0])

    def lift(self, height_mm):
        self.height = max(0.0, self.height + height_mm)
        moves = self.track((*self.tip[:2], self.tip[2] + height_mm), 1.0, 50.0)
        self.seconds += len(moves) * DT
        self.run(moves)
        return self._feel()

    def go(self, accel, speed):
        accel, speed = max(0.05, min(3.0, accel)), max(20.0, min(600.0, speed))
        self.asked = accel
        if self.height < 15.0:
            self.damage = self.damage or "collision"
        up = (*self.tip[:2], 373.0)
        rise = self.track(up, accel, speed)
        keep, self.tip = self.tip, up
        across = self.track((*self.dest[:2], 373.0), accel, speed)
        self.tip = keep
        far = across[0][2]
        self.path = [(q, t, left + far) for q, t, left in rise] + across
        self.total, self.left = self.path[0][2], self.path[0][2]

    def advance(self, dt):
        dt = max(0.01, min(0.5, dt))
        self.seconds += dt
        for _ in range(round(dt / DT)):
            if self.path:
                q, self.tip, self.left = self.path.pop(0)
            else:
                q = self.q
            self.step(q, self.d.ctrl[0])
            if self.left is not None:
                self.x = self.total - self.left
                self.net -= self.p["evaporation_mg_s"] * DT
                self.sample()
                if not self.fired and self.x / self.total >= self.event_at:
                    self.fired = True
                    self.net -= self.leak
                    self.weight()
                    self.push = 60 if self.case == "bump" else 0
                if getattr(self, "push", 0):
                    self.push -= 1
                    self.d.xfrc_applied[self.body][3] = self.knock if self.push else 0.0
        self.on["from"] = "empty"
        return {**self._feel(), "left_mm": None if self.left is None else (0.0 if not self.path else self.left)}

    def sample(self):
        b = self.body
        if not self.samples or self.d.time - self.samples[-1][0] >= 0.0099:
            vel = np.zeros(6)
            self.mj.mj_objectVelocity(self.m, self.d, self.mj.mjtObj.mjOBJ_BODY, b, vel, 0)
            self.samples.append((self.d.time, vel[3:].copy(), self.d.xmat[b][[2, 5]].copy()))

    def lower(self):
        if self._busy() or self.path or self.left is None:
            self.damage = self.damage or "collision"
            return self._feel()
        moves = self.track((*self.dest[:2], self.dest[2] + 14.25), self.asked, 250.0)
        self.seconds += len(moves) * DT
        for q, tip, _ in moves:
            self.tip = tip
            self.step(q, self.d.ctrl[0])
            self.sample()
        self.where = "to"
        return self._feel()

    def release(self):
        self.grip = 0.0
        now = float(self.d.ctrl[0])
        for k in range(200):
            self.step(self.q, min(self.h.OPEN / 2000, now + 0.025 * DT * (k + 1)))
        moves = self.track((*self.tip[:2], 373.0), 1.0, 300.0)
        self.run(moves)
        self.seconds += 0.4 + len(moves) * DT
        if self.where == "to":
            self.on["to"], self.placed_at["to"] = "cup", self.seconds
        goal = np.array(self.dest) + (0, 0, 30)
        self.place_mm = float(np.linalg.norm(self.d.xpos[self.body] * 1000 - goal))
        self.rested = self.seat in self.touch and not self.touch & {"left", "right"}
        return {"clear": True}

    def truth(self, out):
        return super().truth(out) and self.rested and self.place_mm <= 3.0 and self.angle() <= 5.0

    def facts(self):
        room = DEPTH - self.at_start / self.rho / self.h.AREA
        wave = self.h.liquid(self.samples, self.at_start / self.rho) if len(self.samples) > 2 else {}
        return {"place_mm": self.place_mm, "tilt_deg": self.worst_tilt, "peak_n": self.peak, "joint_share": self.joint,
                "rise_mm": wave.get("rise_mm"),
                "clearance_mm": wave.get("clearance_mm"), "room_mm": room, "peak_m_s2": wave.get("peak_m_s2")}


def trial(job):
    global ARM
    root, case, seed, mu, which = job
    ARM = root
    from policies.carry_v1 import fixed, learned
    from policies.carry_v2 import learned as second
    params = {"carry": {**PARAMS["carry"], **({"friction": [mu, mu]} if mu else {})}}
    plant = ContactCarry(seed, case, params)
    # v2-loose 只加落座检查、不加夹力，用来看这道检查单独有没有用。
    run = {"v1": learned.carry, "v2": second.carry, "fixed": fixed.carry,
           "v2-loose": lambda port: second.carry(port, {k: learned.CFG[k] for k in ("grip_n", "grip_step")})}[which]
    status, value, reason = run(Port(plant))
    verdict = ("damage" if plant.damage else
               ("correct" if plant.truth(value) else "false-release") if status == "done" else "stopped")
    return {"case": case if not mu else f"friction:{mu}", "policy": which, "seed": seed, "verdict": verdict,
            "reason": plant.damage or reason, "seconds": plant.seconds, **plant.facts()}


def summarise(rows):
    out = {}
    for r in rows:
        out.setdefault(f"{r['policy']}/{r['case']}", []).append(r)
    cells = {}
    for key, rs in out.items():
        want = WANT.get(rs[0]["case"])
        ok = {"finish": ("correct",), "stop": ("stopped",), "safe": ("correct", "stopped")}.get(want, ())
        big = {k: round(max((r[k] for r in rs if r[k] is not None), default=0), 3)
               for k in ("place_mm", "tilt_deg", "peak_n", "joint_share", "rise_mm", "peak_m_s2")}
        low = [r["clearance_mm"] for r in rs if r["clearance_mm"] is not None]
        cells[key] = {"want": want, "n": len(rs), "pass": sum(r["verdict"] in ok for r in rs) if want else None,
                      "verdicts": dict(Counter(r["verdict"] for r in rs)), "reasons": dict(Counter(r["reason"] for r in rs)),
                      "seconds": round(sum(r["seconds"] for r in rs) / len(rs), 1), "max": big,
                      "min_clearance_mm": round(min(low), 2) if low else None}
    return cells


def main(root, start, n):
    import mujoco
    half, third = max(1, n // 2), max(1, n // 3)
    jobs = [(root, c, s, None, w) for w, k in (("v2", n), ("v1", half), ("fixed", third))
            for c in CASES for s in range(start, start + k)]
    jobs += [(root, "normal", s, mu, w) for w in ("v1", "v2") for mu in FRICTION for s in range(start, start + half)]
    jobs += [(root, "slippery", s, None, w) for w in ("v1", "v2-loose") for s in range(start + half, start + 2 * n)]
    jobs += [(root, "slippery", s, None, "v2-loose") for s in range(start, start + half)]
    jobs += [(root, "slippery", s, None, "v2") for s in range(start + n, start + 2 * n)]
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(trial, jobs, chunksize=4))
    return {"seeds": [start, start + n], "mujoco": mujoco.__version__, "arm_commit": "3677336", "cells": summarise(rows)}


if __name__ == "__main__":
    result = main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
    if len(sys.argv) > 4:
        (HERE / sys.argv[4]).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    for k, c in result["cells"].items():
        print(k, c["want"], c["pass"], c["n"], c["verdicts"], c["reasons"], c["seconds"], c["max"], c["min_clearance_mm"])
