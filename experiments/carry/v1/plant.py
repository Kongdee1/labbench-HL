"""带液搬运的数值装置。策略只拿到 Port，真值只供判分。

单位：质量 mg（杯内净重、读数），长度 mm，时间 s，力 N，角度 °。
液面用机械臂整站的单自由度阻尼自由面模型，只算沿搬运方向。没有液滴、盖缝和接触有限元。
"""

import json
import math
from pathlib import Path

from experiments.cerebellum.v1.plants import Plant, Port  # noqa: F401  Port 供外部使用

HERE = Path(__file__).parent
PARAMS = {"carry": {k: v["range"] for k, v in json.loads((HERE / "params.json").read_text())["params"].items()}}

G = 9.81
RADIUS, DEPTH, TARE = 19.0, 56.0, 52_000.0  # a-jacket-cup
AREA = math.pi * RADIUS**2
ROUTE = 1225.0  # 左架到右架的跨台距离
ORDERS = [500.0, 1_000.0, 5_000.0, 25_000.0, 45_000.0]


class Carry(Plant):
    """起点秤 → 合盖核对 → 夹取 → 跨台 → 落到终点秤 → 复称。"""

    group = "carry"
    budget = 20_000
    public = ("job", "scan", "lid", "slot", "load", "read", "squeeze", "lift", "go", "advance", "lower", "release")
    cases = {
        # 条件变差但应当做完
        "near-full": "finish", "viscous": "finish", "slippery": "finish", "noisy-scale": "finish",
        "slow-settle": "finish", "scale-spike": "finish", "flaky-id": "finish",
        # 途中变了，或者无法证明没变
        "leak": "stop", "leak-edge": "stop", "leak-small": "safe", "gained": "stop",
        # 出发前就不该走
        "lid-open": "stop", "lid-false-latch": "stop", "overfull": "stop", "wrong-cup": "stop",
        "wrong-fill": "stop", "slot-busy": "stop",
        # 搬运中
        "no-grip": "stop", "grip-dead": "stop", "bump": "stop", "halt": "stop", "slot-taken": "stop",
        # 到站后的读数不可信
        "swapped": "stop", "dead-scale": "stop", "one-channel": "stop", "arrival-contact": "stop",
        "arrival-gain": "safe", "no-reference": "stop",
    }

    def __init__(self, seed, case="normal", params=None, size=None):
        self.size = size  # 只给幅度扫描用：泄漏量相对限值的倍数
        super().__init__(seed, case, params or PARAMS)

    def start(self):
        r, p, c = self.rng, self.p, self.case
        self.nominal = r.choice(ORDERS)
        self.rho = 1.0
        frac = r.uniform(-0.0015, 0.0015)
        size = r.uniform(0, 1)
        flip = r.choice([-1, 1])
        if c == "near-full":
            self.nominal = 49_500.0
        if c == "overfull":
            self.nominal = r.uniform(50_500.0, 54_000.0)
        if c == "viscous":
            self.rho, p["slosh_damping"] = 1.26, 0.8
        if c == "slippery":
            p["friction"] = r.uniform(0.11, 0.16)
        if c == "lid-false-latch":  # 盖没合严，按器件库开口杯的蒸发算
            p["evaporation_mg_s"] = 0.02 + 0.06 * size
        if c == "no-grip":
            p["friction"] = r.uniform(0.02, 0.05)
        if c == "noisy-scale":
            p["scale_noise_mg"] *= 3
        if c == "slow-settle":
            p["settle_tau_s"] = r.uniform(1.0, 1.5)
        if c == "wrong-fill":
            frac = flip * (0.02 + 0.08 * size)
        self.limit = 0.002 * self.nominal
        self.net = self.at_start = self.nominal * (1 + frac)
        mult = {"leak": 3 + 17 * size, "leak-edge": 1.3 + 1.2 * size, "leak-small": 0.05 + 0.25 * size,
                "gained": -(3 + 17 * size), "masked-leak": 3 + 17 * size, "biased-leak": 3 + 17 * size}.get(c, 0.0)
        if self.size is not None:
            mult = self.size
        self.leak = mult * self.limit
        self.foreign = 0.0
        self.offset = flip * (3 + 27 * size) * self.limit if c == "arrival-contact" else 0.0
        self.bias = [0.0, max(3.0, 3 * self.limit) * (1 + size) if c == "one-channel" else 0.0]
        if c == "biased-leak":
            self.bias = [self.leak, self.leak]
        # 每站两路，各自的灵敏度和线性误差
        ppm, lin = PARAMS["carry"]["gain_ppm"], p["linearity_mg"]
        self.gain = {s: [1 + r.uniform(*ppm) * 1e-6 for _ in (0, 1)] for s in ("from", "to")}
        self.lin = {s: [r.uniform(-lin, lin) for _ in (0, 1)] for s in ("from", "to")}
        self.zero = {s: [r.uniform(-3, 3) for _ in (0, 1)] for s in ("from", "to")}
        if c == "arrival-gain":
            self.gain["to"] = [g * (1 + flip * 0.003) for g in self.gain["to"]]
        self.where, self.grip, self.slip, self.height = "from", 0.0, 0.0, 0.0
        self.on = {"from": "cup", "to": "empty"}
        self.placed_at, self.phase = {"from": -99.0, "to": -99.0}, r.uniform(0, 6.28)
        self.wave = self.rate = self.x = self.v = 0.0
        self.total = self.accel = self.top = 0.0
        self.event_at = r.uniform(0.3, 0.7)
        self.fired = False
        self.tilt = r.uniform(0.0, 0.3)
        self.crest = 0.0

    # ---- 静态信息和核对 ----
    def job(self):
        return {"cup": "B1", "net_mg": self.nominal, "fill_tolerance": 0.005, "rho": self.rho, "tare_mg": TARE,
                "loss_limit_mg": self.limit, "max_volume_ul": 50_000.0, "radius_mm": RADIUS, "depth_mm": DEPTH,
                "route_mm": ROUTE, "max_accel": 3.0, "max_speed": 600.0, "finger_limit_n": 6.0,
                "tilt_limit_deg": 5.0, "reference_mg": self.p["reference_g"] * 1000,
                "linearity_mg": self.p["linearity_mg"], "readability_mg": 0.1}

    def scan(self):
        self.seconds += 0.3
        if self.case == "flaky-id" and self.rng.random() < 0.4:
            return None
        if self.case == "wrong-cup" or (self.case == "swapped" and self.where == "to"):
            return "B2"
        return "B1"

    def lid(self):
        """锁扣信号和盖角编码器是两路。锁扣说锁上了，盖角不一定同意。"""
        self.seconds += 0.1
        latch = self.case != "lid-open"
        angle = {"lid-open": 110.0, "lid-false-latch": 3.0 + 7.0 * self.event_at}.get(self.case, 0.2)
        return {"latch": latch, "angle_deg": angle + self.noise(0.1)}

    def slot(self):
        self.seconds += 0.2
        return {"occupied": self._busy()}

    def _busy(self):
        return self.case == "slot-busy" or (self.case == "slot-taken" and self.x > 0)

    # ---- 称量 ----
    def load(self, station, what):
        """换秤上的东西：empty、ref、cup。杯子只有真的在那一站才放得上；终点秤上有杯后不能再空秤归零。"""
        if station not in self.on or what not in ("empty", "ref", "cup"):
            raise ValueError("load")
        if what == "cup" and self.where != station:
            return {"ok": False}
        if what != "cup" and station == "to" and self.where == "to":
            return {"ok": False}
        if what == "ref" and self.case == "no-reference" and station == "to":
            return {"ok": False}
        self.seconds += 2.0
        self.on[station], self.placed_at[station] = what, self.seconds
        return {"ok": True}

    def _mass(self, station):
        what = self.on[station]
        if what == "empty":
            return 0.0
        if what == "ref":
            return self.p["reference_g"] * 1000
        return TARE + self.net + self.foreign

    def read(self, station):
        """0.1 s 一次，同时给两路，单位 mg，分辨率 0.1。"""
        self.seconds += 0.1
        if station == "to" and self.case == "dead-scale":
            return (TARE, TARE)
        p, age, m = self.p, self.seconds - self.placed_at[station], self._mass(station)
        ring = p["ring_mg"] * math.exp(-age / p["settle_tau_s"]) * math.cos(self.phase + 19 * age)
        spike = 34.0 * self.rng.choice([-1, 1]) if self.case == "scale-spike" and self.rng.random() < 0.05 else 0.0
        out = []
        for i in (0, 1):
            v = m * self.gain[station][i] + self.zero[station][i] + ring + spike + self.noise(p["scale_noise_mg"])
            if self.on[station] == "cup":
                v += self.lin[station][i]
                if station == "to":
                    v += self.offset + self.bias[i]
            out.append(round(v, 1))
        return tuple(out)

    # ---- 夹取和搬运 ----
    def squeeze(self, force_n):
        self.seconds += 0.4
        self.grip = max(0.0, force_n) * self.p["grip_gain"]
        if self.grip > 6.0:
            self.damage = self.damage or "over-force"
        return self._feel()

    def _feel(self):
        f = 0.0 if self.case == "grip-dead" else self.grip + self.noise(self.p["grip_noise_n"])
        return {"force_n": f, "slip_mm": self.slip + self.noise(self.p["slip_noise_mm"]),
                "tilt_deg": self.tilt + self.noise(self.p["tilt_noise_deg"]), "halt": self.case == "halt" and self.fired}

    def _hold(self, accel, dt):
        """夹力不够时杯子往下滑，滑过 10 mm 就掉。离座不到 10 mm 时只是滑回秤盘，不算掉件。"""
        kg = (TARE + self.net) / 1e6
        need = kg * math.hypot(G, accel) / 2
        have = self.p["friction"] * self.grip
        if have < need:
            self.slip += 40.0 * (1 - have / need) * dt
        if self.height <= 10.0:
            self.slip = min(self.slip, self.height)
        if self.slip > 10.0:
            self.damage = self.damage or "dropped"

    def lift(self, height_mm):
        """抬起或放回（负值），速度 50 mm/s。放回秤盘后滑移清零。"""
        dt = abs(height_mm) / 50.0
        self.seconds += dt
        self.height = max(0.0, self.height + height_mm)
        for _ in range(20):
            self._hold(0.0, dt / 20)
        if self.height == 0.0:
            self.slip = 0.0
        return self._feel()

    def go(self, accel, speed):
        """设定这一程的加速度 m/s² 和速度 mm/s，梯形速度曲线。"""
        self.accel, self.top = max(0.05, min(3.0, accel)), max(20.0, min(600.0, speed))
        self.total = ROUTE
        if self.height < 15.0:  # 没离开秤座就横移
            self.damage = self.damage or "collision"

    def advance(self, dt):
        """推进 dt 秒并返回读数。液面、滑移和泄漏都在这里积分。"""
        dt = max(0.01, min(0.5, dt))
        self.seconds += dt
        if not self.total or self.where != "from":
            for _ in range(10):
                self._hold(0.0, dt / 10)
            return {**self._feel(), "left_mm": None}
        self.on["from"] = "empty"
        n = max(1, round(dt / 0.0025))
        h = dt / n
        a = self.accel * 1000
        level = self.net / self.rho / AREA
        omega = math.sqrt(1.84 * 9810 / RADIUS * math.tanh(1.84 * level / RADIUS))
        for _ in range(n):
            left = self.total - self.x
            if left <= 0.05:
                acc, self.v, self.x = 0.0, 0.0, self.total
            else:
                want = min(self.top, math.sqrt(2 * a * left))
                dv = max(-1.05 * a * h, min(a * h, want - self.v))
                self.v += dv
                self.x = min(self.total, self.x + self.v * h)
                acc = dv / h
            slope = acc / 1000 / G
            self.rate += h * (omega**2 * (slope - self.wave) - 2 * self.p["slosh_damping"] * omega * self.rate)
            self.wave += h * self.rate
            self.crest = max(self.crest, RADIUS * abs(self.wave))
            self._hold(acc / 1000, h)
            self.net -= self.p["evaporation_mg_s"] * h
        if level + self.crest >= DEPTH:
            self.damage = self.damage or "lid-wet"
        if not self.fired and self.x / self.total >= self.event_at:
            self.fired = True
            self.net -= self.leak
            if self.case == "masked-leak":  # 漏掉的同时，杯外沾上同样重的东西
                self.foreign = self.leak
            if self.case == "bump":
                self.tilt += 6.0 + 6.0 * self.event_at
        return {**self._feel(), "left_mm": self.total - self.x}

    def lower(self):
        """落到终点秤。没走到位或座位被占都会撞。"""
        self.seconds += 2.5
        if self._busy() or self.x < self.total or not self.total:
            self.damage = self.damage or "collision"
        self.where = "to"
        return self._feel()

    def release(self):
        self.seconds += 1.0
        self.grip = 0.0
        if self.where == "to":
            self.on["to"], self.placed_at["to"] = "cup", self.seconds
        return {"clear": True}

    def truth(self, out):
        lost = self.at_start - self.net
        return (self.where == "to" and self.grip == 0 and abs(lost) <= self.limit and bool(out)
                and abs(out["net_mg"] - self.net) <= self.limit and self.case not in ("swapped", "wrong-cup"))


PLANTS = {"carry": Carry}
