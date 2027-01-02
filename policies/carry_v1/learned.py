"""带液搬运加到站复称。只用 Port 的读数，不看装置真值。

放行问的是「损失的上界是否低于限值」，不是「有没有看出损失」。
顺序是固定的：终点秤先空秤归零、核参考砝码 → 起点称量 → 合盖核对 → 夹稳 → 搬运 →
再看一次空位 → 落座、松爪 → 杯号 → 等读数稳定 → 复称。复称必须在松爪之后。
"""

import math

DONE, FAILED, UNCERTAIN = "done", "failed", "uncertain"
CFG = {
    "sigmas": 3.0,        # 上界取几个标准差
    "sem_share": 0.08,    # 读数平均的目标标准误，占损失限值的比例
    "sem_floor_mg": 0.08, "sem_cap_mg": 0.3,
    "block": 10, "max_blocks": 60,
    "gain_limit": 1e-3,   # 参考砝码偏离超过千分之一就当秤没校准
    "channel_sigmas": 5.0,
    "grip_n": 2.0, "grip_step": 0.9, "grip_most": 5.5, "slip_mm": 0.15, "slip_abort_mm": 1.5,
    "lid_deg": 1.0, "tilt_deg": 2.0, "crest_share": 0.35, "accel_most": 1.5, "speed": 500.0, "test_lift_mm": 4.0, "clear_mm": 30.0,
    "skip": (),           # 只给对照实验用，正式策略必须为空
}


class Stop(Exception):
    pass


def _stats(v):
    """去掉尖峰后的均值、标准差和个数。"""
    mid = sorted(v)[len(v) // 2]
    mad = sorted(abs(x - mid) for x in v)[len(v) // 2]
    keep = [x for x in v if abs(x - mid) <= max(6 * mad, 0.5)]
    m = sum(keep) / len(keep)
    return m, math.sqrt(sum((x - m) ** 2 for x in keep) / max(1, len(keep) - 1)), len(keep)


def _weigh(port, c, station, what, sem):
    """换上、等到不再衰减、再读到标准误够小。返回两路的 (均值, 标准误)。"""
    if not port.load(station, what)["ok"]:
        raise Stop(UNCERTAIN, f"{station}-{what}-unavailable")
    return _settled(port, c, station, sem)


def _settled(port, c, station, sem):
    def block():
        return [port.read(station) for _ in range(c["block"])]

    def describe(rows):
        return [_stats([r[i] for r in rows]) for i in (0, 1)]

    last, rows = describe(block()), None
    for _ in range(c["max_blocks"]):
        now = block()
        new = describe(now)
        # 已稳：散布不再变小，均值也不再移动。
        calm = all(b[1] >= 0.6 * a[1] and abs(a[0] - b[0]) <= 3.5 * max(a[1], b[1], 0.05) * math.sqrt(2 / c["block"])
                   for a, b in zip(last, new))
        last = new
        if calm:
            rows = now
            break
    if rows is None:
        raise Stop(UNCERTAIN, f"{station}-not-settled")
    for _ in range(c["max_blocks"]):
        out = describe(rows)
        if all(sd < 1e-9 for _, sd, _ in out):
            raise Stop(UNCERTAIN, f"{station}-scale-flat")
        if all(sd / math.sqrt(n) <= sem for _, sd, n in out):
            return [(m, max(sd, 0.03) / math.sqrt(n)) for m, sd, n in out]
        rows += block()
    raise Stop(UNCERTAIN, f"{station}-too-noisy")


def _gross(job, c, station, zero, ref, cup):
    """用本站自己的零点和参考砝码换算毛重，两路合并。返回 (值, 标准差)，线性误差按均匀分布计。"""
    mass, lin, out = job["reference_mg"], job["linearity_mg"] / math.sqrt(3), []
    for (z, sz), (r, sr), (g, sg) in zip(zero, ref, cup):
        scale = mass / (r - z) if r - z > 0.5 * mass else 0.0
        if abs(scale - 1) > c["gain_limit"]:
            raise Stop(UNCERTAIN, f"{station}-scale-out-of-calibration")
        v = (g - z) * scale
        k = v / mass
        out.append((v, math.sqrt(sg**2 + (k * sr) ** 2 + ((1 - k) * sz) ** 2 + lin**2)))
    (a, sa), (b, sb) = out
    if "channels" not in c["skip"] and abs(a - b) > c["channel_sigmas"] * math.hypot(sa, sb):
        raise Stop(UNCERTAIN, f"{station}-channels-disagree")
    return (a + b) / 2, math.hypot(sa, sb) / 2


def _identity(port, want, where):
    for _ in range(8):
        got = port.scan()
        if got is not None:
            if got != want:
                raise Stop(FAILED, f"{where}-wrong-cup")
            return
    raise Stop(UNCERTAIN, f"{where}-unreadable")


def _grip(port, c):
    """离座一点点试提，打滑就放回去加力。夹力读数要跟着指令走。"""
    force = c["grip_n"]
    while force <= c["grip_most"] + 1e-9:
        before = [port.squeeze(force) for _ in range(4)]
        felt = sum(s["force_n"] for s in before) / 4
        if abs(felt - force) > 0.25 * force:
            raise Stop(UNCERTAIN, "grip-sensor")
        zero = sum(s["slip_mm"] for s in before) / 4
        seen = [port.lift(c["test_lift_mm"])]
        seen += [port.advance(0.1) for _ in range(6)]  # 还没下令移动，只是停在原处看
        if sum(s["slip_mm"] for s in seen[-4:]) / 4 - zero < c["slip_mm"]:
            # 搬运时还有横向加速度，再留余量
            port.squeeze(min(c["grip_most"], force * 1.15))
            port.lift(c["clear_mm"] - c["test_lift_mm"])
            return
        port.lift(-c["test_lift_mm"])
        force += c["grip_step"]
    raise Stop(FAILED, "no-grip")


def _accel(job, c, net):
    """液面最大升幅按两倍稳态斜率估，只许用掉一部分净空。"""
    room = job["depth_mm"] - net / job["rho"] / (math.pi * job["radius_mm"] ** 2)
    return min(c["accel_most"], c["crest_share"] * room * 9.81 / (2 * job["radius_mm"]))


def _travel(port, c, accel):
    base = port.advance(0.01)
    port.go(accel, c["speed"])
    for _ in range(600):
        s = port.advance(0.05)
        if s["halt"]:
            raise Stop(FAILED, "halt")
        if abs(s["tilt_deg"]) > c["tilt_deg"]:
            raise Stop(FAILED, "tilt")
        if s["slip_mm"] - base["slip_mm"] > c["slip_abort_mm"]:
            raise Stop(FAILED, "slipping")
        if s["left_mm"] <= 0:
            return
    raise Stop(FAILED, "no-progress")


def carry(port, cfg=None):
    c = cfg or CFG
    job = port.job()
    limit = job["loss_limit_mg"]
    sem = min(c["sem_cap_mg"], max(c["sem_floor_mg"], c["sem_share"] * limit))
    try:
        if job["net_mg"] / job["rho"] > job["max_volume_ul"]:
            raise Stop(FAILED, "overfull")
        _identity(port, job["cup"], "from")
        if port.slot()["occupied"]:
            raise Stop(FAILED, "slot-busy")
        # 终点秤的零点和参考必须在杯子到之前做，到了就做不了。
        to0 = _weigh(port, c, "to", "empty", sem)
        to1 = _weigh(port, c, "to", "ref", sem)
        port.load("to", "empty")
        at0 = _weigh(port, c, "from", "empty", sem)
        at1 = _weigh(port, c, "from", "ref", sem)
        lids = [port.lid() for _ in range(4)]
        ajar = abs(sum(s["angle_deg"] for s in lids) / 4) > c["lid_deg"] and "lid-angle" not in c["skip"]
        if ajar or not all(s["latch"] for s in lids):
            raise Stop(FAILED, "lid")
        before, s0 = _gross(job, c, "from", at0, at1, _weigh(port, c, "from", "cup", sem))
        net = before - job["tare_mg"]
        if abs(net - job["net_mg"]) > job["fill_tolerance"] * job["net_mg"] + 4 * s0:
            raise Stop(FAILED, "wrong-fill")
        if net / job["rho"] > job["max_volume_ul"]:
            raise Stop(FAILED, "overfull")
        _grip(port, c)
        _travel(port, c, _accel(job, c, net))
        if "second-look" not in c["skip"] and port.slot()["occupied"]:
            raise Stop(FAILED, "slot-taken")
        port.lower()
        port.release()
        _identity(port, job["cup"], "to")
        after, s1 = _gross(job, c, "to", to0, to1, _settled(port, c, "to", sem))
        lost, sd = before - after, math.hypot(s0, s1)
        bound = 0.0 if "bound" in c["skip"] else c["sigmas"] * sd
        if "departure" in c["skip"]:  # 对照：不和出发时比，只看到站重量与目标之差
            lost = job["net_mg"] + job["tare_mg"] - after
            lost = abs(lost)
        if lost < -bound - 0.1 * limit:
            raise Stop(UNCERTAIN, "gained")  # 液体不会变多，说明读数或杯外多了东西
        if lost - bound > limit:
            raise Stop(FAILED, "lost")
        if lost + bound > limit:
            raise Stop(UNCERTAIN, "cannot-rule-out-loss")
        return DONE, {"net_mg": after - job["tare_mg"], "lost_mg": lost, "lost_upper_mg": lost + bound}, ""
    except Stop as err:
        return err.args[0], None, err.args[1]


POLICIES = {"carry": carry}
