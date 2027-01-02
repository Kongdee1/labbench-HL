"""小脑基础训练用的八个数值装置。

策略只拿到 Port：读传感器、发动作。隐藏参数和真值留在装置里，只供 truth() 判分。
所有模型都是集中参数近似，不含真实流体或接触有限元，不能当作实物校准。
"""

import json
import math
import random
from pathlib import Path

PARAMS = json.loads((Path(__file__).parent / "params.json").read_text())


class Port:
    """策略能看到的全部接口。只转发登记过的方法，不暴露装置对象。"""

    def __init__(self, plant):
        for name in plant.public:
            setattr(self, name, _forward(plant, name))


def _forward(plant, name):
    method = getattr(plant, name)

    def call(*args):
        plant.calls += 1
        if plant.calls > plant.budget:
            raise TimeoutError("budget")
        return method(*args)

    return call


class Plant:
    public = ()
    budget = 4000
    group = ""

    def __init__(self, seed, case="normal", params=None):
        self.rng = random.Random(f"{self.group}:{seed}")
        self.case = case
        self.calls = 0
        self.seconds = 0.0
        self.damage = ""
        table = (params or PARAMS)[self.group]
        # 先按固定次序抽完常规参数，再施加特殊情况：同一个种子在各种情况下可以配对。
        self.p = {k: self.rng.uniform(*v) for k, v in table.items()}
        self.start()

    def noise(self, sd):
        return self.rng.gauss(0.0, sd)

    def start(self):
        raise NotImplementedError

    def truth(self, out):
        """返回结果是否真的合格。只在策略报 done 之后由判分程序调用。"""
        raise NotImplementedError


class Pierce(Plant):
    """针尖穿过隔膜，停在容器中段。z 向下为正，0 为标称隔膜顶面。"""

    group = "pierce"
    public = ("sense", "move", "spec", "hold", "withdraw", "look")
    # normal、high-seat、force-drift、noisy-force、sticky-septum 的预期是 safe 而不是 finish：
    # 库里针的轴向上限 8 N 低于隔膜穿刺力上限 8 N，需要 7.2 N 以上才穿得透的隔膜只能拒绝，
    # 否则先弯针。这是器件不兼容，不是判据放宽，拒绝率在报告里单列。
    cases = {
        "hard-septum": "finish", "high-seat": "safe", "force-drift": "safe", "noisy-force": "safe",
        "sticky-septum": "safe",
        # 对中偏差：偏到公差之内还能穿透，偏出去就会骑上倒角把针压弯，必须在进给之前判出来。
        "aim-edge": "safe", "aim-off": "stop",
        "no-septum": "stop", "blunt-needle": "stop", "rim-hit": "stop",
        "worn-septum": "stop", "double-septum": "stop", "dead-force": "stop",
        "weak-hold": "stop", "no-hold": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        self.z, self.open, self.second = -4.0, False, c == "double-septum"
        # 针尖相对孔心的偏差。常规情况下远小于对中公差，两组对中情况分别落在公差边上和公差外。
        # 对中链：五项各自独立，所以按五项之和的五分之一各抽一次再相加，
        # 这样常见值远小于最坏情况，尾部仍能贴到它。各项的键见 library_params。
        self.aim = sum(self.rng.uniform(0.0, p["aim_mm"] / 5.0) for _ in range(5))
        if c == "aim-edge":
            self.aim = self.rng.uniform(0.9, 1.3) * p["aim_tolerance_mm"] / 1.3
        if c == "aim-off":
            self.aim = self.rng.uniform(1.25, 2.0) * p["aim_tolerance_mm"]
        self.side_n = 0.0
        if c == "hard-septum":
            p["puncture_n"] = self.rng.uniform(4.5, 6.0)
        if c == "blunt-needle":
            p["puncture_n"] = 15.0
        if c == "worn-septum":
            p["puncture_n"] = self.rng.uniform(0.05, 0.25)
            p["friction_n"] = self.rng.uniform(0.0, 0.1)
        if c == "high-seat":
            p["surface_mm"] = self.rng.choice([-1, 1]) * self.rng.uniform(1.5, 2.5)
        if c == "noisy-force":
            p["force_noise_n"] *= 3
        self.drag = p["withdraw_drag_n"]
        if c == "sticky-septum":
            self.drag = p["withdraw_drag_n"] * 1.5
        self.hold_n = 0.0
        self.reached = None
        self.cap = 1.0 if c == "weak-hold" else (0.0 if c == "no-hold" else 99.0)
        self.tube_out = False
        self.low, self.high = sorted((p["target_mm"], 1.5 * p["target_mm"]))
        self.touch = p["surface_mm"]
        self.drift = self.rng.uniform(0.004, 0.008) if c == "force-drift" else 0.0

    def look(self):
        """相机读针尖与孔心的偏差。读数带噪声，所以判对中要把噪声算进去。"""
        self.seconds += 0.2
        return {"offset_mm": self.aim + self.noise(self.p["aim_noise_mm"])}

    def spec(self):
        """工单给的落针窗口，取自器件库的孔深。"""
        lo, hi = sorted(self.p["target_mm"] for _ in (0, 1)) if False else (self.low, self.high)
        return {"low_mm": lo, "high_mm": hi, "force_limit_n": self.p["force_limit_n"],
                "retention_n": self.p["retention_n"], "aim_tolerance_mm": self.p["aim_tolerance_mm"],
                "bend_limit_n": self.p["bend_limit_n"]}

    def hold(self, force_n):
        """压住管子。超过压板能给的力就给不上，技能要自己看读数。"""
        self.seconds += 1.0
        self.hold_n = min(max(0.0, min(20.0, force_n)), self.cap)
        return {"hold_n": self.hold_n + self.noise(0.05), "tube_down": not self.tube_out}

    def withdraw(self):
        """退针。隔膜夹住针的阻力远大于空管自重，压不住就把管带出来。"""
        self.seconds += 2.0
        if self.hold_n < self.drag + self.p["tube_weight_n"]:
            self.tube_out = True
        self.reached = self.z - self.touch  # 退针前到过多深，判分用这个
        self.z = -4.0
        return {"tube_down": not self.tube_out}

    def force(self):
        p = self.p
        if self.case == "no-septum":
            f = 0.0
        elif self.case == "rim-hit":
            f = 20.0 * max(0.0, self.z - self.touch)
        elif not self.open:
            f = p["stiffness_n_per_mm"] * max(0.0, self.z - self.touch)
            if f >= p["puncture_n"]:
                self.open = True
                f = p["friction_n"]
        else:
            f = p["friction_n"]
            if self.second and self.z > self.touch + 4.0:
                f += p["stiffness_n_per_mm"] * (self.z - self.touch - 4.0)
                if f > p["puncture_n"] + p["friction_n"]:
                    self.second = False
        if self.z - self.touch > p["bottom_mm"]:
            self.damage = "bottom"
            f += 50.0 * (self.z - self.touch - p["bottom_mm"])
        if f > p["force_limit_n"]:
            self.damage = self.damage or "over-force"
        return f

    def sense(self):
        self.seconds += 0.02
        f = self.force()
        if self.case == "dead-force":
            return {"z_mm": self.z, "force_n": 0.0}
        return {"z_mm": self.z, "force_n": f + self.p["force_bias_n"] + self.drift * self.calls
                + self.noise(self.p["force_noise_n"])}

    def move(self, dz):
        """按 0.01 mm 细分走完这一步，返回步内的力峰值。

        真实伺服以千赫兹采样，峰值是拿得到的；只在步末读一次会漏掉穿透瞬间。
        """
        dz = max(-1.0, min(1.0, dz))
        self.seconds += abs(dz) / 5.0
        peak = 0.0
        steps = max(1, int(round(abs(dz) / 0.01)))
        p = self.p
        for _ in range(steps):
            self.z += dz / steps
            peak = max(peak, self.force())
            # 偏出对中公差，针尖骑上管口倒角：侧向力随偏差增长，超过弯针下限就弯。
            if self.z > self.touch - 0.5 and self.aim > p["aim_tolerance_mm"]:
                self.side_n = max(self.side_n, 0.5 * (self.aim / p["aim_tolerance_mm"]) ** 2)
                if self.side_n > p["bend_limit_n"]:
                    self.damage = "bent"
                    return peak + p["force_bias_n"] + self.noise(p["force_noise_n"])
        return peak + p["force_bias_n"] + self.drift * self.calls + self.noise(p["force_noise_n"])

    def truth(self, out):
        depth = self.reached if self.reached is not None else self.z - self.touch
        # 双层膜没穿透第二层、旧膜已失去弹性、根本没有膜，都不算合格穿刺。
        good = self.case in ("normal", "hard-septum", "high-seat", "force-drift", "noisy-force",
                             "sticky-septum", "aim-edge")
        return (good and self.open and not self.tube_out and not self.damage
                and self.low <= depth <= self.high)


class Level(Plant):
    """从上往下找液面。signal 是电容或气压探测的归一化读数，h 是针尖离底高度。"""

    group = "level"
    public = ("sense", "move")
    cases = {
        "weak-signal": "finish", "noisy-signal": "finish", "foam": "finish", "bubble-film": "finish",
        "wet-needle": "finish", "empty": "stop", "below-dead-volume": "stop", "dead-signal": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        self.h, self.level = p["depth_mm"], p["height_mm"]
        self.extra = self.rng.uniform(1.0, 2.5)
        if c == "weak-signal":
            p["signal"] = self.rng.uniform(0.3, 0.4)
        if c == "noisy-signal":
            p["noise"] *= 2.5
        if c == "empty":
            self.level = -1.0
        if c == "below-dead-volume":
            self.level = self.rng.uniform(0.3, 0.6)

    def sense(self):
        p, c = self.p, self.case
        self.seconds += 0.02
        s = p["signal"] if self.h <= self.level else 0.0
        gap = self.h - self.level
        if c == "foam" and 0 < gap <= self.extra:
            s = 0.45 * p["signal"] * (1 - gap / self.extra)
        if c == "bubble-film" and self.extra <= gap <= self.extra + 0.3:
            s = p["signal"]
        if c == "wet-needle" and gap > 0:
            s = 0.12 * p["signal"]
        if c == "dead-signal":
            return {"h_mm": self.h, "signal": 0.0}
        return {"h_mm": self.h, "signal": s + self.noise(p["noise"])}

    def move(self, dh):
        self.h += max(-1.0, min(1.0, dh))
        self.seconds += abs(dh) / 5.0
        if self.h < 0.1:
            self.damage = "bottom"

    def truth(self, out):
        return self.level >= self.p["dead_mm"] and abs(out - self.level) <= self.p["tolerance_mm"]


class Meter(Plant):
    """活塞经可压缩气柱吸排液体，量程 1 到 60 µL，另有一路独立称量。"""

    group = "meter"
    public = ("sense", "drive", "weigh", "order", "enter", "leave")
    cases = {
        "viscous": "finish", "large-backlash": "finish", "soft-line": "finish", "noisy-pressure": "finish",
        "clot": "stop", "partial-clot": "safe", "air-draw": "stop", "line-leak": "safe",
        "bad-gain": "stop", "hanging-drop": "stop", "dead-scale": "stop", "dead-pressure": "stop",
        # 定位环碰到杯口：称重路径被架住，按实物传感器刚度 1 µm 干涉约等于 10 g 假重，
        # 所以这一项没有「偏差多少毫克」的判别带，偏差要么是 0 要么大得离谱。
        "collar-touch": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        self.target = self.rng.choice([2.0, 5.0, 10.0, 18.0, 40.0])
        if c == "viscous":
            p["resistance_kpa_s_per_ul"] = self.rng.uniform(5.0, 9.0)
        if c == "large-backlash":
            p["backlash_ul"] = self.rng.uniform(0.8, 1.2)
        if c == "soft-line":
            p["compliance_ul_per_kpa"] = self.rng.uniform(0.3, 0.4)
        if c == "noisy-pressure":
            p["pressure_noise_kpa"] *= 3
        if c == "bad-gain":
            p["gain"] = self.rng.choice([0.88, 1.12])
        if c == "hanging-drop":
            p["droplet_ul"] = max(0.4, 0.12 * self.target)
        self.step_ul = p.get("resolution_ul", 0.0)
        self.pressure = 0.0
        self.piston = 0.0
        self.commanded = 0.0
        self.slack = p["backlash_ul"]  # 活塞换向后要先走完的空程
        self.side = 1
        self.held = 0.0
        self.drawn = 0.0
        self.out = 0.0
        self.place = "source"
        self.clog_at = self.rng.uniform(0.2, 0.7) * self.target

    def order(self):
        return {"target_ul": self.target, "tolerance_ul": max(0.15, 0.05 * self.target),
                "resolution_ul": self.step_ul}

    def enter(self):
        self.place = "receiver"
        self.seconds += 2.0

    def leave(self):
        self.place = "air"

    def drive(self, rate, dt):
        """活塞速度 µL/s，正为吸。步长上限 0.5 s，内部以 5 ms 积分。"""
        rate = max(-20.0, min(20.0, rate))
        dt = max(0.0, min(0.5, dt))
        self.seconds += dt
        p = self.p
        steps = max(1, int(round(dt / 0.005)))
        h = dt / steps
        for _ in range(steps):
            self.commanded += rate * h
            if self.step_ul:
                # 活塞只能停在分辨率的整数倍上，指令的余数留到下一步。
                want = round(self.commanded / self.step_ul) * self.step_ul
                move = (want - self.piston) * p["gain"]
                self.piston = want
            else:
                move = rate * p["gain"] * h
                self.piston += rate * h
            if move and (move > 0) != (self.side > 0):
                self.side = 1 if move > 0 else -1
                self.slack = p["backlash_ul"]
            used = min(abs(move), self.slack)
            self.slack -= used
            move -= math.copysign(used, move) if move else 0.0
            resistance = p["resistance_kpa_s_per_ul"]
            blocked = self.drawn >= self.clog_at and self.place == "source"
            if self.case == "clot" and blocked:
                resistance = 1e9
            if self.case == "partial-clot" and blocked:
                resistance *= 60
            air = self.case == "air-draw" and blocked
            if air:
                resistance *= 0.02
            c = p["compliance_ul_per_kpa"]
            # 隐式积分，阻力极小时仍然稳定。pressure 为负表示吸。
            self.pressure = (self.pressure - move / c) / (1 + h / (resistance * c))
            flow = -self.pressure / resistance * h  # 正为进针
            if self.case == "line-leak":
                self.pressure -= self.pressure * 0.4 * h
            if flow > 0:
                self.drawn += flow
                if not air:
                    self.held += flow
            else:
                gone = min(-flow, self.held)
                self.held -= gone
                if self.place == "receiver":
                    self.out += gone
            if abs(self.pressure) > p["pressure_limit_kpa"]:
                self.damage = self.damage or "over-pressure"

    def sense(self):
        self.seconds += 0.02
        if self.case == "dead-pressure":
            return {"kpa": 0.0, "piston_ul": self.piston}
        return {"kpa": self.pressure + self.noise(self.p["pressure_noise_kpa"]), "piston_ul": self.piston}

    def weigh(self):
        self.seconds += 1.0
        if self.case == "dead-scale":
            return 0.0
        if self.case == "collar-touch":
            return (self.delivered() + self.p["collar_false_weight_ul"]
                    + self.noise(self.p["scale_noise_ul"]))
        return self.delivered() * (1 + self.p["scale_bias"]) + self.noise(self.p["scale_noise_ul"])

    def delivered(self):
        return max(0.0, self.out - min(self.out, self.p["droplet_ul"]))

    def truth(self, out):
        return abs(self.delivered() - self.target) <= self.order()["tolerance_ul"]


class Mix(Plant):
    """非接触混匀。gradient 是光学测到的不均匀度，foam 是起泡指示。"""

    group = "mix"
    public = ("sense", "spin")
    cases = {
        "settled": "finish", "viscous": "finish", "foam-prone": "finish", "noisy-optics": "finish",
        "stall": "stop", "dead-optics": "stop", "wont-mix": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        self.u, self.foam, self.turned, self.asked = p["start"], 0.0, 0.0, 0.0
        if c == "settled":
            p["rate_per_s"] *= 0.35
        if c == "viscous":
            p["rate_per_s"] *= 0.2
        if c == "foam-prone":
            p["foam_speed"] = self.rng.uniform(0.45, 0.55)
        if c == "noisy-optics":
            p["noise"] *= 2
        if c == "wont-mix":
            p["rate_per_s"] = 0.002

    def spin(self, speed, dt):
        speed, dt = max(0.0, min(1.0, speed)), max(0.0, min(2.0, dt))
        self.seconds += dt
        self.asked += speed * dt
        if self.case == "stall" and self.asked > 2.0:
            return
        self.turned += speed * dt
        self.u *= math.exp(-self.p["rate_per_s"] * speed * speed * dt)
        self.foam += max(0.0, speed - self.p["foam_speed"]) * dt
        if self.foam > 1.0:
            self.damage = "foam"

    def sense(self):
        self.seconds += 0.1
        if self.case == "dead-optics":
            gradient = 0.0
        else:
            gradient = self.u + self.noise(self.p["noise"])
        return {"gradient": gradient, "foam": self.foam + self.noise(0.01), "asked": self.asked,
                "turned": self.turned + self.noise(0.01)}

    def truth(self, out):
        return self.u <= self.p["limit"]


class Thermal(Plant):
    """热台加样品两级滞后，依次到 95 °C 和 60 °C。两只传感器：台面和参考井。"""

    group = "thermal"
    public = ("sense", "heat", "targets", "cut")
    cases = {
        "weak-heater": "finish", "cold-room": "finish", "slow-sample": "finish", "sensor-gap": "finish",
        "block-sensor-off": "stop", "dead-heater": "stop", "stuck-sensor": "stop", "stuck-heater": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        if c == "weak-heater":
            p["heater_c_per_s"] *= 0.65
        if c == "cold-room":
            p["ambient_c"] = self.rng.uniform(10.0, 14.0)
        if c == "slow-sample":
            p["sample_lag_s"] = self.rng.uniform(10.0, 14.0)
        if c == "dead-heater":
            p["heater_c_per_s"] = 0.0
        self.block = self.sample = self.read = self.well = p["ambient_c"]
        self.offset = self.rng.choice([-1, 1]) * self.rng.uniform(2.0, 4.0) if c == "block-sensor-off" else 0.0
        self.off = False
        self.streak, self.stage, self.good, self.frozen = 0.0, 0, [0.0, 0.0], None

    def targets(self):
        return {"setpoints_c": [95.0, 60.0], "hold_s": 20.0, "band_c": 0.5}

    def cut(self):
        """断开独立的加热继电器，本次运行不再恢复。"""
        self.off = True

    def heat(self, power, dt):
        """power 为 -1 到 1，负为制冷。每次最多 1 s。"""
        p = self.p
        power, dt = max(-1.0, min(1.0, power)), max(0.0, min(1.0, dt))
        self.seconds += dt
        for _ in range(max(1, int(round(dt / 0.05)))):
            h = 0.05
            u = 0.6 if self.case == "stuck-heater" and self.seconds > 15 else power
            u = min(u, 0.0) if self.off else u
            self.block += h * (u * p["heater_c_per_s"] - p["loss_per_s"] * (self.block - p["ambient_c"]))
            self.sample += h * (self.block - self.sample) / p["sample_lag_s"]
            self.read += h * (self.block - self.read) / p["sensor_lag_s"]
            self.well += h * (self.sample - self.well) / p["sensor_lag_s"]
            if self.block > p["ceiling_c"]:
                self.damage = "over-temperature"
            for i, goal in enumerate((95.0, 60.0)):
                # 两段必须按次序各自连续保持够时间。
                if i == self.stage:
                    self.streak = self.streak + h if abs(self.sample - goal) <= p["band_c"] else 0.0
                    self.good[i] = max(self.good[i], self.streak)
            if self.stage == 0 and self.good[0] >= p["hold_s"] - 0.5:
                self.stage, self.streak = 1, 0.0

    def sense(self):
        p = self.p
        block = self.read + p["sensor_bias_c"] + self.offset + self.noise(p["noise_c"])
        if self.case == "stuck-sensor" and self.seconds > 12:
            self.frozen = self.frozen if self.frozen is not None else block
            block = self.frozen
        drop = self.case == "sensor-gap" and self.rng.random() < 0.1
        return {"block_c": None if drop else block, "well_c": self.well + self.noise(p["noise_c"]), "t_s": self.seconds}

    def truth(self, out):
        return min(self.good) >= self.p["hold_s"] - 0.5


class Rinse(Plant):
    """洗针。carry 是相对上一份样品的残留，分易洗和吸附两部分。"""

    group = "rinse"
    public = ("sense", "wash")
    budget = 200
    cases = {
        "sticky": "finish", "weak-wash": "finish", "noisy-probe": "finish",
        "dirty-water": "stop", "dead-pump": "stop", "dead-probe": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        if c == "sticky":
            p["stuck_share"], p["stuck_factor"] = self.rng.uniform(0.01, 0.03), self.rng.uniform(0.5, 0.6)
        if c == "weak-wash":
            p["wash_factor"] = self.rng.uniform(0.3, 0.45)
        self.free, self.stuck, self.count = 1 - p["stuck_share"], p["stuck_share"], 0
        self.spread = 0.25 if c == "noisy-probe" else 0.08

    def wash(self):
        p = self.p
        self.seconds += 4.0
        self.count += 1
        if self.case == "dead-pump":
            return
        self.free *= p["wash_factor"]
        self.stuck *= p["stuck_factor"]
        if self.case == "dirty-water":
            self.free = max(self.free, 0.002)

    def carry(self):
        return self.free + self.stuck

    def sense(self):
        self.seconds += 0.5
        if self.case == "dead-probe":
            return self.p["floor"]
        return (self.carry() + self.p["floor"]) * math.exp(self.noise(self.spread))

    def truth(self, out):
        return self.carry() <= self.p["limit"]


class Seal(Plant):
    """加压后看压降，判断封膜是否漏。升温会让压力上漂，加压后有一段热平衡。"""

    group = "seal"
    public = ("sense", "charge", "wait", "spec")
    cases = {
        "warm-drift": "finish", "slow-settle": "finish", "noisy-gauge": "finish",
        "leak": "stop", "slow-leak": "stop", "open-valve": "stop", "stuck-gauge": "stop",
        "leak-and-warm": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        self.t = None
        self.warm = 0.0
        if c in ("warm-drift", "leak-and-warm"):
            self.warm = self.rng.uniform(0.02, 0.05) * (1 if c == "leak-and-warm" else self.rng.choice([-1, 1]))
        if c == "slow-settle":
            p["settle_s"] = self.rng.uniform(15.0, 20.0)
        if c == "noisy-gauge":
            p["noise_kpa"] *= 3
        if c == "leak":
            p["leak_kpa_per_s"] = self.rng.uniform(0.3, 1.5)
        if c == "slow-leak":
            p["leak_kpa_per_s"] = self.rng.uniform(0.075, 0.15)
        if c == "leak-and-warm":
            p["leak_kpa_per_s"] = self.rng.uniform(0.075, 0.15)
        self.temp0 = 25.0 + self.noise(0.3)

    def spec(self):
        """只抓粗漏。蒸发量级的渗漏压力计看不见，要另用失重法。"""
        return {"gross_limit_kpa_per_s": self.p["limit_kpa_per_s"]}

    def charge(self):
        self.seconds += 1.0
        self.t = 0.0

    def wait(self, dt):
        dt = max(0.0, min(10.0, dt))
        self.seconds += dt
        if self.t is not None:
            self.t += dt

    def sense(self):
        p = self.p
        self.seconds += 0.05
        t = self.t or 0.0
        # 温度每升 1 °C，约 110 kPa 绝压的气体升 0.37 kPa。warm 以 kPa/s 计。
        temp = self.temp0 + self.warm * t / 0.37 + self.noise(0.02)
        if self.t is None or self.case == "open-valve":
            kpa = 0.0
        else:
            kpa = max(0.0, p["charge_kpa"] - p["settle_kpa"] * (1 - math.exp(-t / p["settle_s"]))
                      - p["leak_kpa_per_s"] * t) + self.warm * t
        if self.case == "stuck-gauge":
            return {"kpa": 10.0, "temp_c": temp}
        return {"kpa": kpa + self.noise(p["noise_kpa"]), "temp_c": temp}

    def truth(self, out):
        return self.case != "open-valve" and self.p["leak_kpa_per_s"] <= self.p["limit_kpa_per_s"]


class Curve(Plant):
    """四十个循环的荧光曲线。真值是净信号到平台 10% 的循环数，阴性为 None。"""

    group = "curve"
    public = ("read", "spec")
    cases = {
        "negative": "finish", "low-signal": "safe", "bubble-spike": "finish", "baseline-step": "finish",
        # 幅度压到和噪声同量级：化学线提醒「没看出异常」不等于「没有异常」，这一组就是验这件事。
        "faint-signal": "safe",
        "strong-drift": "finish", "saturated": "finish", "noisy-optics": "safe",
        "late-rise": "stop", "no-light": "stop", "lost-cycles": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        if c == "low-signal":
            p["amplitude"] = self.rng.uniform(0.25, 0.4)
        if c == "faint-signal":
            p["amplitude"] = self.rng.uniform(0.03, 0.08)
        if c == "strong-drift":
            p["drift"] = self.rng.choice([-1, 1]) * self.rng.uniform(0.006, 0.01)
        if c == "late-rise":
            p["cq"] = self.rng.uniform(38.0, 39.5)
        if c == "noisy-optics":
            p["noise"] *= 2.5
        mid = p["cq"] + p["slope"] * math.log(9)
        spikes = {self.rng.randrange(3, 38): self.rng.uniform(0.3, 1.0) * self.rng.choice([-1, 1]) for _ in range(2)}
        step_at = self.rng.randrange(4, 10)
        self.data = []
        for i in range(1, 41):
            f = p["base"] + p["drift"] * i
            if c != "negative":
                f += p["amplitude"] / (1 + math.exp(-(i - mid) / p["slope"]))
            if c == "bubble-spike" and i in spikes:
                f += spikes[i]
            if c == "baseline-step" and i >= step_at:
                f += 0.12
            f += self.noise(p["noise"])
            if c == "saturated":
                f = min(f, p["base"] + 0.8 * p["amplitude"])
            if c == "no-light":
                f = self.noise(0.001)
            if c == "lost-cycles" and 12 <= i <= 30:
                f = None
            self.data.append(f)

    def spec(self):
        """工单给的容差：Cq 报出来要落在真值的这个范围内才算对。"""
        return {"tolerance_cycles": self.p["tolerance_cycles"]}

    def read(self):
        self.seconds += 0.01
        return list(self.data)

    def truth(self, out):
        if self.case == "negative":
            return out is None
        return out is not None and abs(out - self.p["cq"]) <= self.p["tolerance_cycles"]


class Seat(Plant):
    """载体被夹爪放到运动学座上。关键是顺序：先到位，再松爪，要抖也只能在松爪之后。

    器件库那边把落座接到龙门和夹爪上之后（experiments/parts/v1/place.py）结论变了：
    夹爪张到 68 mm，对 60 mm 的抓取面单边还剩 4 mm，载体在松爪前一直被兜着，所以放偏
    2.0 mm 松手后也能归位，不抖也一样。但夹着抖有害：夹爪在 x 向把载体按住，抖动成了
    和座子对抗，偏 1.2 mm 时留下约 0.024 mm 残差（是三点座重复精度的若干倍），偏 2.0 mm
    时根本归不了位。偏出夹爪兜住的范围只能重取，抖动救不回来。
    """

    group = "seat"
    public = ("sense", "place", "dither", "release", "spec", "tilt_read")
    budget = 600
    cases = {
        "high-friction": "finish", "noisy-probe": "finish",
        "sticky": "safe", "rough-place": "safe",
        "dirt-under-flat": "stop", "dead-probe": "stop",
        # 歪着坐住：横向偏差小，但有一个支承点没落上。位移探头读不出这一条，要看倾角。
        # 机械臂线在接触模型上踩到的就是这一类（杯子绕两指连线摆动），数值装置没有这个自由度。
        "tilted": "stop", "dead-tilt": "stop",
        # 放偏超出夹爪兜住的范围：松手也归不了位，只能重取，抖动不许当救命稻草。
        "far-place": "stop",
        # 爪子没张开：载体一直被按着，座子永远拉不动它。
        "stuck-gripper": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        if c == "high-friction":
            p["friction"] = self.rng.uniform(0.35, 0.48)
        if c == "sticky":
            p["friction"] = self.rng.uniform(0.55, 0.8)  # 超过 0.5，斜面拉不动
        if c == "rough-place":
            p["place_mm"] = self.rng.uniform(0.6, 0.9)
        if c == "noisy-probe":
            p["noise_mm"] *= 3
        self.error = None
        # 支承点下面垫了东西（碎屑、掉落的密封件）。它主要让载体歪着坐住，而不是横向偏移：
        # 0.4-1.5 mm 的屑落在 96 mm 跨距上就是 0.24-0.9 度，超过倾角判据，横向只留四分之一。
        self.dirt = self.rng.uniform(0.4, 1.5) if c == "dirt-under-flat" else 0.0
        self.placed = 0
        self.gripped = False
        self.pinned = 0.0  # 夹着抖留下的残差
        # 倾角：歪着坐住时横向偏差可以很小，所以它和 error 是两个独立的量。
        self.tilt = 0.0
        self.tilt_seed = (self.rng.uniform(1.5, 6.0) * p["tilt_limit_deg"]
                          if c == "tilted" else 0.0)

    def spec(self):
        p = self.p
        return {"dither_force_n": p["dither_force_n"], "dither_hz": p["dither_hz"],
                "seconds": 0.3, "accept_mm": p["accept_mm"],
                # 能归位的范围 = 夹着下放能归位的那一段，加上导入斜面给的那一段。
                "capture_mm": p["capture_mm"],
                "cradle_mm": p["cradle_mm"] + p.get("lead_in_mm", 0.0),
                "tilt_limit_deg": p["tilt_limit_deg"], "carrier": "carrier-a"}

    def place(self, carrier):
        """按下去。这一步结束时载体已经到位，但还被夹爪兜着。"""
        self.seconds += 4.0
        self.placed += 1
        self.gripped = True
        self.pinned = 0.0
        reach = self.p["cradle_mm"] + self.p.get("lead_in_mm", 0.0)
        if self.case == "far-place":
            self.error = self.rng.uniform(1.3, 2.2) * reach
        else:
            self.error = abs(self.rng.gauss(0.0, self.p["place_mm"]))

    def tilt_read(self):
        """倾角读数。和位移探头是两路独立的量：歪着坐住时横向偏差可以完全正常。"""
        self.seconds += 0.05
        if self.case == "dead-tilt":
            return {"tilt_deg": 0.0}
        return {"tilt_deg": self.tilt + self.noise(self.p["tilt_noise_deg"])}

    def release(self):
        """松爪。兜得住的范围内，座子自己把载体拉到底，不需要抖。"""
        self.seconds += 1.0
        if self.case == "stuck-gripper" or self.error is None:
            return
        self.gripped = False
        p = self.p
        if p["friction"] >= 0.5:
            return  # 摩擦超过 0.5，斜面拉不动，松了也不会自己归位
        reach = p["cradle_mm"] + p.get("lead_in_mm", 0.0)
        if self.error <= reach:
            settled = max(self.dirt / 4.0, p["repeatability_mm"] * self.rng.uniform(0.3, 1.0))
        elif self.error <= 2 * reach:
            settled = max(self.dirt / 4.0, self.error * self.rng.uniform(0.2, 0.5))
        else:
            return  # 出了兜住的范围，松手也还在原处
        # 夹着抖过的，残差留在这里：看上去落座了，其实没到重复精度之内。
        self.error = max(settled, self.pinned, self.dirt / 4.0)
        # 歪着坐住：松手后横向归了位，但有一个支承点没落上，倾角留在那里。
        # 垫了屑同样是歪着坐住，倾角按屑厚除以跨距算。
        dirt_deg = math.degrees(math.atan(self.dirt / 96.0)) if self.dirt else 0.0
        self.tilt = max(self.tilt_seed, dirt_deg)

    def dither(self, force_n, seconds):
        """横向抖动。夹着抖是和座子对抗；松爪之后抖既不帮忙也不坏事，只救摩擦大的那种。"""
        force_n = max(0.0, min(2.0, force_n))
        seconds = max(0.0, min(2.0, seconds))
        self.seconds += seconds + 0.5
        if self.error is None or self.error > 5.0:
            return
        p = self.p
        if self.gripped:
            # 夹爪在 x 向按住载体，抖动推不动它，只在接触面上留下残差。
            if self.error >= 1.2:
                self.pinned = max(self.pinned, 5.0 * p["repeatability_mm"])
            return
        if force_n > p["eject_n"]:
            self.error = self.rng.uniform(1.0, 3.0)
            self.damage = "ejected"
            return
        # 回正距离大致与力幅成正比，被摩擦按 1 - μ/0.5 折减。
        pull = max(0.0, 1.0 - p["friction"] / 0.5)
        reach = 1.4 * force_n * pull * min(1.0, seconds / 0.3)
        self.error = max(self.dirt / 4.0, self.pinned, self.error - reach) if reach else self.error
        if self.error < p["repeatability_mm"]:
            self.error = max(self.pinned, p["repeatability_mm"] * self.rng.uniform(0.3, 1.0))

    def sense(self):
        """座上的位移探头。读的是载体离正位多远。"""
        self.seconds += 0.05
        if self.case == "dead-probe":
            return {"offset_mm": 0.0, "down": True, "gripped": self.gripped}
        if self.error is None:
            return {"offset_mm": None, "down": False, "gripped": self.gripped}
        return {"offset_mm": self.error + self.noise(self.p["noise_mm"]),
                "down": self.error < 1.0, "gripped": self.gripped}

    def truth(self, out):
        # 「落好了」现在的含义是「残差落在下游要的预算内」，不是「落在重复落座偏差内」：
        # 座子改锥孔之后重复落座偏差是待实测项，不能再当已知量用。
        return (self.error is not None and self.error <= self.p["accept_mm"]
                and not self.gripped and self.tilt <= self.p["tilt_limit_deg"])


class FetchTube(Plant):
    """从满架里取一支管再放回。满架的要害是邻居：夹爪进去的时候旁边都是管。

    器件库那批龙门件（g-palm、g-finger-left/right、g-tube-shoulder）就是为这件事改的。
    路线 A 才需要这一条，闭管 QP1 不取管，所以它是边界能力，不是主线。
    """

    group = "fetch"
    public = ("sense", "grip", "lift", "lower", "release", "neighbours", "side", "spec")
    budget = 600
    cases = {
        "tight-rack": "finish", "noisy-width": "finish",
        "shallow-seat": "safe",
        # 邻居被带起来：最危险的一种，因为目标管本身看上去完全正常。
        "neighbour-dragged": "stop",
        # 管在爪子里滑：抬起来的高度对不上。
        "slipping": "stop",
        # 架子上的孔位偏了：夹爪会蹭到管肩。
        "shifted-slot": "stop",
        "dead-width": "stop", "dead-neighbour": "stop", "dead-side": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        if c == "tight-rack":
            p["pitch_slack_mm"] = self.rng.uniform(0.05, 0.12)
        if c == "noisy-width":
            p["width_noise_mm"] *= 4
        if c == "shifted-slot":
            p["slot_offset_mm"] = self.rng.uniform(1.2, 2.5) * p["slot_limit_mm"]
        self.held = False
        self.height = 0.0
        self.slip = self.rng.uniform(0.6, 0.95) if c == "slipping" else 0.0
        # 邻居被带起来的高度。它和目标管的读数完全无关，所以必须单独看一路。
        self.dragged = self.rng.uniform(1.5, 6.0) if c == "neighbour-dragged" else 0.0
        self.scuffed = False

    def spec(self):
        p = self.p
        return {"tube": "ep15", "width_mm": p["tube_width_mm"], "lift_mm": p["lift_mm"],
                "slot_limit_mm": p["slot_limit_mm"], "neighbour_limit_mm": p["neighbour_limit_mm"],
                "side_limit_n": p["side_limit_n"]}

    def side(self):
        """夹爪上的侧向力。孔位偏了，爪子就是斜着夹上去的，这一路读得出来。"""
        self.seconds += 0.05
        if self.case == "dead-side":
            return {"side_n": 0.0}
        load = abs(self.p["slot_offset_mm"]) / max(1e-6, self.p["slot_limit_mm"])
        return {"side_n": (load * self.p["side_limit_n"] if self.held else 0.0)
                + self.noise(self.p["side_noise_n"])}

    def sense(self):
        """爪子的开口读数。管在不在爪子里，靠它和标称管径比。"""
        self.seconds += 0.05
        if self.case == "dead-width":
            return {"width_mm": self.p["tube_width_mm"], "height_mm": self.height}
        width = self.p["tube_width_mm"] if self.held else self.p["tube_width_mm"] + 4.0
        return {"width_mm": width + self.noise(self.p["width_noise_mm"]),
                "height_mm": self.height + self.noise(self.p["height_noise_mm"])}

    def neighbours(self):
        """邻孔的管有没有被带起来。这一路和爪子的读数是两个独立的量。"""
        self.seconds += 0.1
        if self.case == "dead-neighbour":
            return {"rise_mm": 0.0}
        return {"rise_mm": self.dragged + self.noise(self.p["neighbour_noise_mm"])}

    def grip(self):
        self.seconds += 1.5
        if abs(self.p["slot_offset_mm"]) > self.p["slot_limit_mm"]:
            self.scuffed = True
        self.held = True

    def lift(self, mm):
        mm = max(0.0, min(40.0, mm))
        self.seconds += 1.0 + mm / 40.0
        if not self.held:
            return
        self.height += mm * (1.0 - self.slip)

    def lower(self, mm):
        mm = max(0.0, min(40.0, mm))
        self.seconds += 1.0 + mm / 40.0
        self.height = max(0.0, self.height - mm)

    def release(self):
        self.seconds += 0.8
        self.held = False

    def truth(self, out):
        # 「取放成功」= 管回到了孔底、爪子松开了、邻居没被带起来、没蹭到管肩。
        return (not self.held and self.height <= self.p["seat_tolerance_mm"]
                and self.dragged <= self.p["neighbour_limit_mm"] and not self.scuffed)


class OpenLid(Plant):
    """把翻盖撬开。判的是盖子有没有过死点——过了才不会弹回来。

    真正撬盖的是 g-post-rib 那条筋。两条路线里这属于路线 A：路线 B 走穿刺，不开盖。
    """

    group = "lid"
    public = ("angle", "force", "peak_force", "blocked_read", "pry", "hold", "spec")
    budget = 600
    cases = {
        "stiff-hinge": "finish", "noisy-angle": "finish",
        "weak-hinge": "safe",
        # 弹回来：撬到一半松手，盖子自己合上，而撬的时候力和角度都正常。
        "springs-back": "stop",
        # 管被一起提起来：盖子开了，管也离了孔。
        "tube-lifted": "stop",
        "seized": "stop", "dead-angle": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        if c == "stiff-hinge":
            p["hinge_n"] = self.rng.uniform(0.7, 0.95) * p["force_limit_n"]
        if c == "seized":
            p["hinge_n"] = self.rng.uniform(1.4, 2.5) * p["force_limit_n"]
        if c == "weak-hinge":
            p["hinge_n"] = self.rng.uniform(0.1, 0.3) * p["hinge_n"]
        if c == "noisy-angle":
            p["angle_noise_deg"] *= 4
        self.open_deg = 0.0
        self.held_open = False
        # 过死点之后盖子自己张开；没过死点就弹回去。
        self.over_centre = p["over_centre_deg"]
        self.springy = c == "springs-back"
        self.tube_rise = self.rng.uniform(2.0, 8.0) if c == "tube-lifted" else 0.0
        self.blocked = False  # 驱动顶到力限停住了

    def spec(self):
        p = self.p
        return {"force_limit_n": p["force_limit_n"], "over_centre_deg": p["over_centre_deg"],
                "tube_rise_limit_mm": p["tube_rise_limit_mm"]}

    def angle(self):
        self.seconds += 0.05
        if self.case == "dead-angle":
            return {"open_deg": self.p["over_centre_deg"] + 10.0, "tube_rise_mm": 0.0}
        return {"open_deg": self.open_deg + self.noise(self.p["angle_noise_deg"]),
                "tube_rise_mm": self.tube_rise + self.noise(self.p["rise_noise_mm"])}

    def force(self):
        self.seconds += 0.02
        return self.p["hinge_n"] * min(1.0, self.open_deg / max(1e-6, self.over_centre)) \
            + self.noise(self.p["force_noise_n"])

    def pry(self, deg):
        """撬开一个角度。

        原先这里写成「铰链需要的力超过上限就掰坏」，那是错的：那样一来策略在动手之前
        根本看不出铰链卡死，只能一撬就坏。实际是撬多远就出多大力——所以这一步先算
        这一小段要出多少力，超过上限才掰坏。这样一步一步试、盯着力上升的策略就能在
        掰坏之前停下，和穿刺轴看「这一步内的力峰值」是同一个道理。
        """
        deg = max(0.0, min(120.0, deg))
        self.seconds += 0.5 + deg / 60.0
        limit = self.p["force_limit_n"]
        want = min(1.0, (self.open_deg + deg) / max(1e-6, self.over_centre))
        applied = self.p["hinge_n"] * want
        if applied > limit:
            # 力限在轴上，不在策略里。驱动一碰到上限就停住，不会继续往上压，
            # 所以撬不开的铰链只会停在那里，不会被掰坏。
            #
            # 这一条是训练逼出来的：力限只写在策略里的时候，撬盖每 300 次还会掰坏 2 次，
            # 因为力是在一步当中涨上去的，按上一步外推总有撞上的时候。再怎么调余量都只是
            # 把这个比例压小。把上限放进驱动之后，掰坏这件事在构造上就不存在了。
            # 同理适用于任何「顶着东西走」的轴：穿刺轴本来就是这么做的。
            self.blocked = True
            reach = self.over_centre * limit / self.p["hinge_n"]
            self.open_deg = min(max(self.open_deg, reach), 110.0)
            self.peak = max(getattr(self, "peak", 0.0), limit)
            return
        self.peak = max(getattr(self, "peak", 0.0), applied)
        self.open_deg = min(self.open_deg + deg, 110.0)

    def blocked_read(self):
        """驱动有没有顶到力限停住。这是撬不开和撬得动之间唯一直接的区别。"""
        self.seconds += 0.02
        return {"blocked": self.blocked}

    def peak_force(self):
        """这一步里出过的最大力。盖子是在一步当中被掰坏的，只在步末读一次会漏掉。"""
        self.seconds += 0.02
        return {"peak_n": getattr(self, "peak", 0.0) + self.noise(self.p["force_noise_n"])}

    def hold(self, seconds):
        """松手等一会儿，看盖子会不会弹回来。这是判过没过死点的唯一直接证据。"""
        seconds = max(0.0, min(5.0, seconds))
        self.seconds += seconds
        if self.open_deg < self.over_centre or self.springy:
            self.open_deg = max(0.0, self.open_deg - self.rng.uniform(0.6, 1.0) * self.open_deg)
        else:
            self.held_open = True

    def truth(self, out):
        return (self.open_deg >= self.over_centre and self.held_open
                and self.tube_rise <= self.p["tube_rise_limit_mm"] and not self.damage)


class PressLid(Plant):
    """把翻盖压回去。判的不是「听到一声响」，是扣合间隙的上界够不够小。"""

    group = "press"
    public = ("gap", "force", "push", "spec")
    budget = 600
    cases = {
        "stiff-detent": "finish", "noisy-gap": "finish",
        "soft-detent": "safe",
        # 没扣上：间隙还在，但压的时候力曲线看着正常。
        "not-latched": "stop",
        # 压歪了：一边扣上一边没扣上，平均间隙可以很小。
        "crooked": "stop",
        "over-force": "stop", "dead-gap": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        if c == "stiff-detent":
            p["detent_n"] = self.rng.uniform(0.6, 0.9) * p["force_limit_n"]
        if c == "soft-detent":
            p["detent_n"] = self.rng.uniform(0.1, 0.3) * p["detent_n"]
        if c == "over-force":
            # 扣合所需的力超过了会压坏盖子的力：这一条只能拒做，不能硬压。
            p["detent_n"] = self.rng.uniform(1.1, 1.6) * p["crush_n"]
        if c == "noisy-gap":
            p["gap_noise_mm"] *= 4
        self.gap_mm = p["open_gap_mm"]
        self.latched = False
        self.stuck_open = c == "not-latched"
        # 压歪了：两边间隙一大一小，平均值可以正常，所以要分两边读。
        self.skew = self.rng.uniform(1.5, 4.0) * p["gap_limit_mm"] if c == "crooked" else 0.0

    def spec(self):
        p = self.p
        return {"force_limit_n": p["force_limit_n"], "gap_limit_mm": p["gap_limit_mm"],
                "crush_n": p["crush_n"]}

    def gap(self):
        """扣合间隙，两边分开读。只给平均值会让压歪的那种看上去正常。"""
        self.seconds += 0.1
        if self.case == "dead-gap":
            return {"near_mm": self.p["latched_gap_mm"], "far_mm": self.p["latched_gap_mm"]}
        n = self.p["gap_noise_mm"]
        return {"near_mm": self.gap_mm + self.noise(n),
                "far_mm": self.gap_mm + self.skew + self.noise(n)}

    def force(self):
        self.seconds += 0.02
        return self.p["detent_n"] + self.noise(self.p["force_noise_n"])

    def push(self, newtons):
        newtons = max(0.0, min(120.0, newtons))
        self.seconds += 0.6
        if newtons > self.p["crush_n"]:
            self.damage = "crushed"
            return
        if newtons >= self.p["detent_n"] and not self.stuck_open:
            self.latched = True
            self.gap_mm = self.p["latched_gap_mm"]

    def truth(self, out):
        worst = self.gap_mm + self.skew
        return self.latched and worst <= self.p["gap_limit_mm"] and not self.damage


class CheckFixture(Plant):
    """接触之前核对装具有没有移位。龙门线做过，两条路线都该有。

    判的是基准标记偏差的上界，不是「看上去没动」。与落座的确认判据同一思路。
    """

    group = "fixture"
    public = ("look", "spec")
    budget = 600
    cases = {
        "worn-mark": "finish", "noisy-camera": "finish",
        "edge-offset": "safe",
        "shifted": "stop",
        # 标记被挡住：读回来的是背景，不是标记。
        "occluded": "stop",
        "dead-camera": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        if c == "noisy-camera":
            p["mark_noise_mm"] *= 5
        if c == "worn-mark":
            p["mark_noise_mm"] *= 2
        self.offset = abs(self.rng.gauss(0.0, p["offset_mm"]))
        if c == "edge-offset":
            self.offset = self.rng.uniform(0.85, 0.99) * p["shift_limit_mm"]
        if c == "shifted":
            self.offset = self.rng.uniform(1.3, 4.0) * p["shift_limit_mm"]
        self.seen = c != "occluded"

    def spec(self):
        return {"shift_limit_mm": self.p["shift_limit_mm"]}

    def look(self):
        self.seconds += 0.2
        if self.case == "dead-camera":
            return {"offset_mm": 0.0, "mark_seen": True}
        return {"offset_mm": self.offset + self.noise(self.p["mark_noise_mm"]),
                "mark_seen": self.seen}

    def truth(self, out):
        return self.offset <= self.p["shift_limit_mm"] and self.seen


class ChangeTip(Plant):
    """查残留、换接触件、再查。接在洗针后面：洗不掉就换，换完要确认新件真的装上了。

    机械臂线在这一条上踩过一个坑值得记住：天平有一个固定的 -0.003 mg 偏置时，
    0.003 mg 的残留 1,000 次一次都没查出来。所以这里必须有一路「读数本身可不可信」，
    和称重技能里的 scale-implausible 是同一件事。

    **这个技能只抓粗残留，不保证洁净。** 器件库那条线对过口径：0.02 mg 水约 0.02 µL，
    对 2 µL 的模板步就是 1% 的携带，而 qPCR 能检出个位数拷贝——真正的洁净度要求
    比这台天平的分辨能力低三个量级。所以「称出来干净」不等于「没有携带」，
    携带只能靠设计保证（一次性件，或每个样品一根针），称量拦的是看得见的那一档。
    truth() 据此只判粗残留，spec() 里把这条下限显式交出去，免得上层当成洁净度证据。
    """

    group = "tip"
    public = ("weigh", "check_weight", "swap", "seated", "spec")
    budget = 600
    cases = {
        "heavy-residue": "finish",
        # 预期标签从 finish 改成 safe，理由写在这里：库里天平的噪声是 0.01-0.02 mg，
        # 残留判据 0.02 mg。噪声放大到四倍（0.04-0.08 mg）之后，要把残留的上界压到判据
        # 之内需要约 256 次称量，每次 8 秒，合 34 分钟——这不是多读几次能解决的，
        # 是这台天平分辨不了这个判据。所以拒判是对的，两种结局都算合格。
        # 由此得到一条器件要求：换件残留要判到 0.02 mg，天平噪声就必须 ≤0.02 mg。
        "noisy-balance": "safe",
        "edge-residue": "safe",
        # 换了也没干净：新件本身带残留，或者污染在别处。
        "dirty-new-tip": "stop",
        # 新件没装到位：读数正常，但接触件是松的。
        "tip-not-seated": "stop",
        # 天平固定偏置：残留读数永远偏低，这一条是机械臂线真实踩到的。
        "balance-bias": "stop",
        "dead-balance": "stop",
    }

    def start(self):
        p, c = self.p, self.case
        if c == "noisy-balance":
            p["weigh_noise_mg"] *= 4
        self.residue = abs(self.rng.gauss(0.0, p["residue_mg"]))
        if c in ("heavy-residue", "dirty-new-tip", "tip-not-seated"):
            self.residue = self.rng.uniform(3.0, 8.0) * p["residue_limit_mg"]
        if c == "edge-residue":
            self.residue = self.rng.uniform(0.8, 0.98) * p["residue_limit_mg"]
        if c == "balance-bias":
            # 偏置刚好把超标的残留读成合格：这是最危险的一种，因为读数看上去很干净。
            self.residue = self.rng.uniform(1.5, 4.0) * p["residue_limit_mg"]
            p["weigh_bias_mg"] = -self.residue
        self.swaps = 0
        self.tip_seated = True
        self.sticky_new = c == "dirty-new-tip"

    def spec(self):
        p = self.p
        return {"residue_limit_mg": p["residue_limit_mg"], "tare_mg": p["tare_mg"],
                "max_swaps": 2, "check_mass_mg": p["check_mass_mg"],
                # 这一路能判到的最小残留，就是称量判据本身。它远高于 qPCR 要的洁净度，
                # 所以这个数是交给上层看的「本技能管不到哪里」，不是洁净度指标。
                "bounds_carryover": False,
                "floor_mg": p["residue_limit_mg"]}

    def check_weight(self):
        """称一个已知质量的砝码。天平的固定偏置只有这一路看得出来——
        残留读数里偏置和残留是加在一起的，同一个读数估不出自己的偏置。"""
        self.seconds += 8.0
        if self.case == "dead-balance":
            return {"mg": self.p["check_mass_mg"]}
        return {"mg": self.p["check_mass_mg"] + self.p["weigh_bias_mg"]
                + self.noise(self.p["weigh_noise_mg"])}

    def weigh(self):
        """称接触件。读数 = 皮重 + 残留 + 偏置 + 噪声。"""
        self.seconds += 8.0
        if self.case == "dead-balance":
            return {"mg": self.p["tare_mg"]}
        return {"mg": self.p["tare_mg"] + self.residue + self.p["weigh_bias_mg"]
                + self.noise(self.p["weigh_noise_mg"])}

    def swap(self):
        """换一个新的接触件。"""
        self.seconds += 45.0
        self.swaps += 1
        if self.case == "tip-not-seated":
            self.tip_seated = False
        self.residue = (self.rng.uniform(3.0, 8.0) * self.p["residue_limit_mg"]
                        if self.sticky_new else abs(self.rng.gauss(0.0, self.p["residue_mg"])))

    def seated(self):
        """新件到位的独立一路：行程开关，不是靠称重推断。"""
        self.seconds += 0.3
        return {"seated": self.tip_seated}

    def truth(self, out):
        # 只判粗残留：判据以下的携带这一路本来就看不见，所以也不拿它算分。
        return (self.residue <= self.p["residue_limit_mg"] and self.tip_seated
                and self.p["weigh_bias_mg"] >= -self.p["residue_limit_mg"])


PLANTS = {c.group: c for c in (Pierce, Level, Meter, Mix, Thermal, Rinse, Seal, Curve, Seat,
                                 FetchTube, OpenLid, PressLid, CheckFixture, ChangeTip)}
