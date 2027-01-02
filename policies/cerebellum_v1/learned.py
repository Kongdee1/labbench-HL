"""小脑技能：看传感器决定下一步，拿不准就停。只用标准库，不含神经网络。

每个函数返回 (状态, 数值, 原因)。状态沿用技能契约：done、failed、uncertain。
阈值集中在 CFG，由开发种子上的搜索选定，冻结后不再改动。
"""

import math
from statistics import median

DONE, FAILED, UNCERTAIN = "done", "failed", "uncertain"

CFG = {
    "pierce": {"contact_n": 0.3, "drop_n": 0.4, "weak_n": 0.7, "step_mm": 0.1, "fine_mm": 0.02, "squash_mm": 2.5, "margin": 0.9, "slow_at": 0.35, "rise_n": 0.4},
    "level": {"ratio": 0.7, "floor": 0.2, "confirm": 5},
    "meter": {"pull_kpa": 12.0, "settle_kpa": 0.1, "gap": 0.6},
    "mix": {"speed": 0.7, "goal": 0.022, "reads": 9, "most": 500},
    "thermal": {"gain": 0.4, "gap_c": 1.2, "excess_c": 0.3, "cold_gap_c": 0.8},
    "rinse": {"goal": 0.00006, "most": 16},
    "seal": {"settle_cap_s": 60.0, "watch_s": 60.0, "limit": 0.04, "lost_kpa": 4.0},
    "seat": {"reject_mm": 8.0, "tries": 8, "stall": 0.97, "slack_share": 0.2, "more_reads": 150},
    "curve": {"rise": 7.0, "left": 3.0, "spread": 0.10, "floor_max": 0.03},
    "fetch": {"reads": 15, "grip_margin_mm": 1.0, "lift_share": 0.6},
    "lid": {"step_deg": 7.0, "tries": 20, "hold_s": 1.5, "reads": 9, "margin": 1.05, "min_step_deg": 0.4},
    "press": {"reads": 9, "start_share": 0.6, "step_share": 0.25, "tries": 6},
    "fixture": {"reads": 15, "slack_share": 0.25, "more_reads": 200},
    "tip": {"reads": 25, "swaps": 2, "bias_share": 0.5},
}


def slope(xs, ys):
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0


def pierce(port, cfg=None):
    """先空走取零点和零漂，碰到膜后看力的上升和突降。突降才算穿过，再按接触点量深度。"""
    c = cfg or CFG["pierce"]
    window = port.spec()
    # 对中要在任何进给之前单独确认：器件库给的对中公差 1.3 mm 比夹爪兜住载体的 2.0 mm 还严，
    # 所以载体落座合格不等于针对得准。偏出公差针会骑上管口倒角被压弯，那是换针，不是重试，
    # 所以这一步必须在碰到东西之前做完。
    tol = window.get("aim_tolerance_mm")
    if tol:
        aims = [port.look()["offset_mm"] for _ in range(9)]
        mid = sum(aims) / len(aims)
        sd = math.sqrt(sum((a - mid) ** 2 for a in aims) / (len(aims) - 1))
        if sd < 1e-12:
            return UNCERTAIN, None, "aim-camera-flat"
        # 判的是「偏差的上界是否还在公差之内」，不是「这一次读数有没有超」。
        if mid + 2 * sd / math.sqrt(len(aims)) > tol:
            return FAILED, None, "aim-out-of-tolerance"
    goal_mm = 0.5 * (window["low_mm"] + window["high_mm"])
    stop_n = window["force_limit_n"]
    # 退针前必须压住管子：隔膜夹针的阻力比空管自重大两个数量级，压不住管就跟着针走。
    want = window.get("retention_n", 0.0)
    if want:
        got = port.hold(want)
        if got["hold_n"] < 0.8 * want or not got["tube_down"]:
            return FAILED, None, "no-retention"
    count = 0

    def raw(n):
        nonlocal count
        reads = [port.sense()["force_n"] for _ in range(n)]
        count += n + 1  # 一次移动也占一拍
        return sum(reads) / n

    first = [port.sense()["force_n"] for _ in range(20)]
    if max(first) - min(first) < 1e-9:
        return FAILED, None, "force-sensor-flat"
    spread = math.sqrt(sum((v - sum(first) / 20) ** 2 for v in first) / 19)
    n = 5 if spread < 0.09 else 20
    # 不动时先看一段，把零点和零漂分开：漂移会被误认成接触。
    free, z, trace = [], -4.0, []
    for _ in range(12):
        f = raw(5)
        free.append((count, f))
    touch = peak = None
    creep = slope(*zip(*free))
    zero = sum(b for _, b in free) / 12 - creep * sum(a for a, _ in free) / 12

    def load():
        f = raw(n)
        return f, f - zero - creep * count

    # 噪声大时所有判据一起放宽：一次尖峰不能当成穿透，也不能当成撞击。
    rise = max(c["rise_n"], 6 * spread)
    drop = max(c["drop_n"], 5 * spread)
    weak = max(c["weak_n"], 5 * spread)
    touch_n = max(c["contact_n"], 5 * spread)
    net = 0.0
    while True:
        # 力一上来就改用细步：限值是损伤阈值，一步 0.1 mm 在硬物上就能冲过去。
        step = c["step_mm"] if net < c["slow_at"] * stop_n else c["fine_mm"]
        # move 返回这一步内的力峰值：穿透是瞬间的事，只看步末会漏掉。
        spike = port.move(step) - zero - creep * count
        z += step
        before = net
        f, net = load()
        net = max(net, spike)
        if touch is None:
            if net > touch_n:
                touch, peak = z - 0.1, net
            else:
                free.append((count, f))
                xs, ys = [a for a, _ in free], [b for _, b in free]
                creep = slope(xs, ys)
                zero = sum(ys) / len(ys) - creep * sum(xs) / len(xs)
            if z > 4.0:
                return FAILED, None, "no-septum"
            continue
        trace.append((z, net))
        # 峰值已经是这一步里最大的力，不必再外推。
        if net > c["margin"] * stop_n:
            return FAILED, None, "over-force"
        if z - touch > c["squash_mm"]:
            # 压进去这么多还没破，说明顶的是硬物，不是隔膜。
            return FAILED, None, "hard-contact"
        peak = max(peak, net)
        if peak - net > drop:
            break
        if z - touch > window["high_mm"] - 0.2:
            return FAILED, None, "not-pierced"
    if peak < weak:
        return UNCERTAIN, None, "septum-worn"
    # 继续下探到落针窗口中点。这一段里摩擦力应当基本不变，任何明显上升都意味着
    # 下面还有一层膜或者别的东西，不能当作已经进到液体里。
    goal, base = touch + goal_mm, load()[1]
    while z < goal - 1e-9:
        spike = port.move(c["step_mm"]) - zero - creep * count
        z += c["step_mm"]
        now = load()[1]
        base = min(base, now)
        if spike - base > rise or now - base > rise:
            return FAILED, None, "second-contact"
    if want:
        if not port.withdraw()["tube_down"]:
            return FAILED, None, "tube-followed-needle"
    return DONE, z - touch, ""


def level(port, cfg=None):
    """信号要持续，而且要达到浸没后的满幅。泡沫和液膜达不到其中一项。"""
    c = cfg or CFG["level"]

    def read(n=8):
        s = [port.sense() for _ in range(n)]
        return s[0]["h_mm"], sum(v["signal"] for v in s) / n, max(v["signal"] for v in s) - min(v["signal"] for v in s)

    h, base, spread = read(20)
    if spread < 1e-9:
        return FAILED, None, "probe-flat"
    trace = []
    while h > 0.35:
        port.move(-0.1)
        h, s, _ = read()
        trace.append((h, s - base))
    tail = [s for h, s in trace if h < 0.75]
    full = median(tail)
    if full < c["floor"]:
        return FAILED, None, "no-liquid"
    # 从下往上找：满幅一直保持到哪个高度，那里就是液面。
    top, misses = None, 0
    for h, s in reversed(trace):
        if s >= c["ratio"] * full:
            top, misses = h, 0
        else:
            misses += 1
            if misses >= c["confirm"]:
                break
    if top is None or top < 0.8:
        return FAILED, None, "below-dead-volume"
    return DONE, top + 0.05, ""


def meter(port, cfg=None):
    """按压力调流速，用压力起跳识别空程，压力归零才算吸完；排完再与称量核对。"""
    c = cfg or CFG["meter"]
    job = port.order()
    goal, tol = job["target_ul"], job["tolerance_ul"]
    idle = [port.sense()["kpa"] for _ in range(20)]
    if max(idle) - min(idle) < 1e-9:
        return FAILED, None, "pressure-sensor-flat"
    zero = sum(idle) / 20
    noise = math.sqrt(sum((v - zero) ** 2 for v in idle) / 19)

    def kpa(n=4):
        return sum(port.sense()["kpa"] for _ in range(n)) / n - zero

    def settle(limit):
        for _ in range(240):
            if abs(kpa(8)) < max(c["settle_kpa"], 1.5 * noise):
                return True
            port.drive(0.0, 0.5)
        return False

    def stroke(sign, amount):
        """走完空程后再推 amount。空程由压力离开零点判断，不假定是多少。"""
        edge, step, lost = max(0.25, 5 * noise), 0.02, 0.0
        cap = max(5.0, 2.0 * goal)
        while abs(kpa()) < edge:
            port.drive(sign * step / 0.01, 0.01)
            lost += step
            if lost > cap:
                return "no-response"
        return push(sign, amount)

    def push(sign, amount):
        """在没有空程的前提下推 amount。压力高就慢，低就快。"""
        moved, rate = 0.0, 1.0
        while moved < amount - 1e-9:
            p = abs(kpa(2))
            if p > 1.8 * c["pull_kpa"]:
                return "blocked"
            rate = min(20.0, rate * 1.3) if p < c["pull_kpa"] * 0.6 else (rate * 0.5 if p > c["pull_kpa"] else rate)
            if rate < 0.02:
                return "blocked"
            dt = min(0.05 if rate > 2 else 0.2, (amount - moved) / rate)
            port.drive(sign * rate, dt)
            moved += rate * dt
        return "" if settle(amount) else "pressure-held"

    # 多吸一点，再在原液里回排一小段。换向空程就此走完，排液时不再换向。
    why = stroke(1, goal + 1.0) or stroke(-1, 0.4)
    if why:
        return FAILED, None, f"draw:{why}"
    port.enter()
    why = push(-1, goal)
    port.leave()
    if why:
        return FAILED, None, f"dispense:{why}"
    weighs = [port.weigh() for _ in range(5)]
    if max(weighs) - min(weighs) < 1e-9:
        return UNCERTAIN, None, "scale-flat"
    # 称出来的量根本不在可能的范围里（例如称重路径被架住），就不要再拿它去比对。
    if min(weighs) > goal + 10 * tol or max(weighs) < -10 * tol:
        return UNCERTAIN, None, "scale-implausible"
    got = sum(weighs) / 5
    if abs(got - goal) > c["gap"] * tol:
        return UNCERTAIN, got, "volume-mismatch"
    return DONE, got, ""


def mix(port, cfg=None):
    """看到不均匀度降下去才停。起泡就降速，转数和指令对不上就停。"""
    c = cfg or CFG["mix"]

    def look():
        r = [port.sense() for _ in range(c["reads"])]
        means = [sum(v[k] for v in r) / len(r) for k in ("gradient", "foam", "asked", "turned")]
        gs = [v["gradient"] for v in r]
        mg = means[0]
        sd = math.sqrt(sum((x - mg) ** 2 for x in gs) / max(1, len(gs) - 1))
        # 放行要的是不均匀度的上界低于目标，不是一次读数的均值低于目标。
        return means, max(gs) - min(gs), 2 * sd / math.sqrt(len(gs))

    (start, foam0, _, _), spread, _ = look()
    if spread < 1e-9 or start < 0.3:
        return UNCERTAIN, None, "optics-flat"
    speed, last = c["speed"], start
    for turn in range(c["most"]):
        port.spin(speed, 1.0)
        (g, foam, asked, turned), _, bound = look()
        if asked - turned > 0.3:
            return FAILED, None, "stall"
        if foam > foam0 + 0.05:
            speed, foam0 = max(0.25, speed * 0.8), foam
        if g + bound < c["goal"]:
            (g, *_), _, bound = look()
            if g + bound < c["goal"]:
                return DONE, g, ""
        if turn == 40:
            if g > 0.9 * start:
                return FAILED, None, "no-progress"
    return FAILED, None, "not-uniform"


def thermal(port, cfg=None):
    """台面传感器管快，参考井管准。常温下先对表，稳态再对一次，对不上就停。"""
    c = cfg or CFG["thermal"]
    job = port.targets()

    def stop(reason):
        port.cut()
        port.heat(-1.0, 1.0)
        return FAILED, None, reason

    first = [port.sense() for _ in range(10)]
    seen = [v["block_c"] for v in first if v["block_c"] is not None]
    if not seen:
        return stop("block-sensor-missing")
    cold = sum(v["well_c"] for v in first) / 10
    if abs(sum(seen) / len(seen) - cold) > c["cold_gap_c"]:
        return stop("sensors-disagree")
    block, same, sent, strength, excess = seen[-1], 0, [], 0.0, 0.0
    for goal in job["setpoints_c"]:
        held, trim, wells, blocks = 0.0, 0.0, [], []
        for _ in range(900):
            s = port.sense()
            for _ in range(8):  # 丢帧就立刻重读，不拿旧值顶替
                if s["block_c"] is not None:
                    break
                s = port.sense()
            else:
                return stop("block-sensor-missing")
            same = same + 1 if s["block_c"] == block else 0
            block = s["block_c"]
            well = s["well_c"]
            wells.append(well)
            blocks.append(block)
            if same >= 5:
                return stop("sensor-stuck")
            climb = blocks[-1] - blocks[-2] if len(blocks) > 1 else 0.0
            # 指令已经收小，台面还在快速上升：加热不听指挥，趁没超温先断。
            # 加热能力由满功率升温段现场学到，再和刚才的指令对比，滞后按两拍算。
            if len(blocks) > 3 and min(sent[-3:]) >= 1.0:
                strength = max(strength, climb)
            extra = climb - strength * max(0.0, max(sent[-3:], default=0.0))
            excess = max(0.0, excess + extra) if strength else 0.0
            if excess > c["excess_c"]:
                return stop("heater-stuck-on")
            if max(block, well) > 100.5:
                return stop("over-temperature")
            if goal > 90 and s["t_s"] > 25 and max(block, well) < cold + 8:
                return stop("heater-dead")
            if len(wells) >= 30:
                # 参考井已经不动，台面却还差着一截：不是滞后，是两只传感器不一致。
                rate = (sum(wells[-10:]) - sum(wells[-30:-20])) / 10 / 10.0
                gap = sum(blocks[-20:]) / 20 - sum(wells[-20:]) / 20
                if abs(gap) > c["gap_c"] and abs(rate) < 0.04:
                    return stop("sensors-disagree")
            far = goal - well
            if abs(far) < 2.0:
                trim = max(-2.0, min(2.0, trim + 0.025 * far))
            lead = max(-3.0, min(3.0, 0.25 * far)) if abs(far) > 0.5 else 0.0
            power = c["gain"] * (min(97.0, goal + trim + lead) - block) + 0.0035 * (goal - 25)
            port.heat(power, 0.5)
            sent.append(power)
            held = held + 0.5 if abs(far) < 0.33 else 0.0
            if held >= job["hold_s"] + 3.0:
                break
        else:
            return stop("not-reached")
    return DONE, None, ""


def rinse(port, cfg=None):
    """洗到探头读数低于目标为止。开始时必须看得见脏，否则探头不可信。"""
    c = cfg or CFG["rinse"]

    def read():
        return median(port.sense() for _ in range(9))

    before = read()
    if before < 0.1:
        return UNCERTAIN, None, "probe-blind"
    history = [before]
    for n in range(c["most"]):
        port.wash()
        now = read()
        history.append(now)
        if now < c["goal"]:
            return DONE, now, ""
        if len(history) > 3 and now > 0.85 * history[-4]:
            return FAILED, now, "not-getting-cleaner"
    return FAILED, history[-1], "still-dirty"


def seal(port, cfg=None):
    """先等热平衡，再用斜率判断。温度漂移按测到的温度扣掉。"""
    c = cfg or CFG["seal"]
    # 判据来自器件库，只抓粗漏；蒸发量级的渗漏压力计看不见，要另做失重法。
    limit = port.spec()["gross_limit_kpa_per_s"]
    rest = [port.sense()["kpa"] for _ in range(10)]
    if sum(rest) / 10 > 1.0:
        return UNCERTAIN, None, "gauge-not-zero"
    port.charge()
    full = sum(port.sense()["kpa"] for _ in range(10)) / 10
    if full < 5.0:
        return FAILED, None, "no-pressure"
    # 等到压力不再自己往下掉为止：热平衡有多慢，现场测，不按固定时长。
    last = None
    for _ in range(int(c["settle_cap_s"] / 5)):
        port.wait(5.0)
        now = sum(port.sense()["kpa"] - 0.37 * port.sense()["temp_c"] for _ in range(4)) / 4
        if last is not None and abs(now - last) < max(5.0 * limit, 0.02):
            break
        last = now
    # 漏得快时，等平衡这段时间气已经跑光，再看斜率反而是平的。
    if sum(port.sense()["kpa"] for _ in range(10)) / 10 < full - c["lost_kpa"]:
        return FAILED, None, "fast-leak"
    ts, ps = [], []
    for i in range(int(c["watch_s"] / 2)):
        r = [port.sense() for _ in range(4)]
        ts.append(2.0 * i)
        ps.append(sum(v["kpa"] - 0.37 * v["temp_c"] for v in r) / 4)
        port.wait(2.0)
    leak = -slope(ts, ps)
    return (DONE, leak, "") if leak < limit else (FAILED, leak, "leak")


WIDTH = (1.6, 0.25)


def _sigmoid_fit(xs, ys, noise):
    """固定拐点和陡度时其余三项是线性的，因此只需在两维上搜索。"""
    best = None

    def solve(mid, width):
        cols = [(1.0, x / 40.0, 1 / (1 + math.exp(max(-60.0, min(60.0, -(x - mid) / width))))) for x in xs]
        a = [[sum(r[i] * r[j] for r in cols) + (1e-9 if i == j else 0) for j in range(3)] for i in range(3)]
        b = [sum(r[i] * y for r, y in zip(cols, ys)) for i in range(3)]
        for i in range(3):
            for j in range(i + 1, 3):
                k = a[j][i] / a[i][i]
                a[j] = [u - k * v for u, v in zip(a[j], a[i])]
                b[j] -= k * b[i]
        w = [0.0] * 3
        for i in (2, 1, 0):
            w[i] = (b[i] - sum(a[i][j] * w[j] for j in range(i + 1, 3))) / a[i][i]
        err = sum((sum(p * q for p, q in zip(w, r)) - y) ** 2 for r, y in zip(cols, ys))
        # 扩增效率有化学上的范围，陡度不会任意取值。信号弱时这条先验才起作用。
        err += (noise * (width - WIDTH[0]) / WIDTH[1]) ** 2
        return err, mid, width, w

    grid = [(12 + 1.5 * i, 1.0 + 0.3 * j) for i in range(23) for j in range(5)]
    best = min(solve(*g) for g in grid)
    dm, dw = 0.75, 0.15
    while dm > 0.01:
        near = [solve(best[1] + i * dm, max(0.6, best[2] + j * dw)) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        new = min(near)
        if new[0] >= best[0]:
            dm, dw = dm / 2, dw / 2
        best = min(best, new)
    return best


def _spread(xs, mid, width, amp, noise):
    """由拟合的灵敏度推出 Cq 的标准差，信号太弱时它会变大。"""
    rows = []
    for x in xs:
        g = 1 / (1 + math.exp(max(-60.0, min(60.0, -(x - mid) / width))))
        d = amp * g * (1 - g) / width
        rows.append((1.0, x / 40.0, g, -d, -d * (x - mid) / width))
    a = [[sum(r[i] * r[j] for r in rows) + (1e-12 if i == j else 0) for j in range(5)] for i in range(5)]
    a[4][4] += (noise / WIDTH[1]) ** 2
    want = [0.0, 0.0, 0.0, 1.0, -math.log(9)]
    b = list(want)
    for i in range(5):
        for j in range(i + 1, 5):
            k = a[j][i] / a[i][i]
            a[j] = [u - k * v for u, v in zip(a[j], a[i])]
            b[j] -= k * b[i]
    w = [0.0] * 5
    for i in range(4, -1, -1):
        w[i] = (b[i] - sum(a[i][j] * w[j] for j in range(i + 1, 5))) / a[i][i]
    return noise * math.sqrt(max(0.0, sum(u * v for u, v in zip(w, want))))


def curve(port, cfg=None):
    """整条曲线拟合，剔掉离群点和削顶段。没长到能认出平台就不报数。"""
    c = cfg or CFG["curve"]
    data = port.read()
    points = [(i + 1, v) for i, v in enumerate(data) if v is not None]
    if len(points) < 36:
        return UNCERTAIN, None, "lost-cycles"
    if median(v for _, v in points) < 0.05:
        return UNCERTAIN, None, "no-light"
    # 单点尖峰：和左右邻点的中值差得远。
    diffs = [abs(points[i][1] - points[i - 1][1]) for i in range(1, len(points))]
    noise = max(0.002, median(diffs) / 0.95)
    keep = []
    for i, (x, y) in enumerate(points):
        near = [points[j][1] for j in (i - 2, i - 1, i + 1, i + 2) if 0 <= j < len(points)]
        if abs(y - median(near)) < max(0.2, 8 * noise):
            keep.append((x, y))
    # 削顶：最高处若有一串完全相同的值，只留第一点之前。
    top = max(y for _, y in keep)
    flat = [x for x, y in keep if top - y < 1e-9]
    if len(flat) >= 3:
        keep = [(x, y) for x, y in keep if x < flat[0]]
    # 开头的基线台阶：找到最大的单步跳变，把前段丢掉。
    early = [(abs(keep[i][1] - keep[i - 1][1]), i) for i in range(1, len(keep)) if keep[i][0] <= 11]
    jump, at = max(early)
    still = max(0.002, median(d for d, _ in early) / 0.95)
    after = abs(keep[at + 1][1] - keep[at][1])
    if jump > 8 * still and after < 0.5 * jump:
        keep = keep[at:]
    xs, ys = [x for x, _ in keep], [y for _, y in keep]
    k = slope(xs, ys)
    mean_x, mean_y = sum(xs) / len(xs), sum(ys) / len(ys)
    line = math.sqrt(sum((y - mean_y - k * (x - mean_x)) ** 2 for x, y in keep) / (len(keep) - 2))
    err, mid, width, (b0, b1, amp) = _sigmoid_fit(xs, ys, still)
    fit = math.sqrt(err / (len(keep) - 5))
    # 判阴性要的是「扩增量的上限足够低」，不是「没看出扩增」。化学线提醒的这一点是对的：
    # 拟合不显著时，幅度的上界可能仍然高于检出底线，那时候只能说不知道。
    floor = c["rise"] * fit
    sigma_amp = 2 * fit / math.sqrt(len(keep))
    flat_enough = line < 1.6 * fit or amp < floor
    if flat_enough:
        # 底线本身由这条曲线的噪声决定。噪声大到底线高过可报的最小扩增量时，
        # 「阴性」这个结论根本不在这条曲线的能力范围内，只能说不知道。
        if floor > c["floor_max"]:
            return UNCERTAIN, None, "noise-above-floor"
        if amp + 2 * sigma_amp < floor:
            return DONE, None, ""  # 扩增量的上界低于检出底线：判阴性
        return UNCERTAIN, None, "cannot-rule-out-rise"
    if mid > xs[-1] - c["left"] and len(flat) < 3:
        return UNCERTAIN, None, "late-rise"
    if _spread(xs, mid, width, amp, fit) > c["spread"]:
        return UNCERTAIN, None, "signal-too-weak"
    cq = mid - width * math.log(9)
    # 模型给出的 Cq 标准差在弱信号上会偏乐观，所以再要一个不靠同一个模型的估计：
    # 把循环分成奇偶两套各拟合一次，两个 Cq 不一致就说明这条曲线定不住 Cq。
    # 这和落座加倾角、称重问「读数可能对吗」是同一条——第二个独立判据胜过更细的阈值。
    tol = port.spec()["tolerance_cycles"] if hasattr(port, "spec") else None
    if tol:
        halves = []
        for start in (0, 1):
            part = keep[start::2]
            if len(part) < 8:
                halves = []
                break
            hx, hy = [x for x, _ in part], [y for _, y in part]
            herr, hmid, hwidth, _ = _sigmoid_fit(hx, hy, still)
            halves.append(hmid - hwidth * math.log(9))
        if len(halves) == 2 and abs(halves[0] - halves[1]) > tol:
            return UNCERTAIN, None, "cq-split-disagrees"
    return DONE, cq, ""


def seat(port, cfg=None):
    """落座：按下去、松爪、确认。要抖只能在松爪之后，夹着抖是和座子对抗。

    器件库那边把落座接到龙门和夹爪上之后（experiments/parts/v1/place.py）给的三条：
    载体在松爪前一直被夹爪兜着，兜得住的范围内松手就能归位，不需要抖；夹着抖反而会留
    残差，偏差大时根本归不了位；放偏超出兜住的范围只能重取，抖动救不回来。
    所以这里的顺序是死的：先读放置偏差并据此决定重取，再松爪，再确认，抖动只当救急。
    """
    c = cfg or CFG["seat"]
    spec = port.spec()

    def look(n=25):
        """取均值，并按读数自己的散布给出均值的不确定度。"""
        values = [port.sense()["offset_mm"] for _ in range(n)]
        if any(v is None for v in values):
            return None, 0.0, 0.0
        mean = sum(values) / n
        sd = math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1))
        return mean, max(values) - min(values), 2 * sd / math.sqrt(n)

    port.place(spec["carrier"])
    first, spread, slack = look()
    if first is None:
        return FAILED, None, "not-placed"
    if spread < 1e-9:
        return UNCERTAIN, None, "probe-flat"
    # 放偏超出夹爪兜住的范围就重取。这一步必须在松爪之前判，松了手就救不回来了。
    if first - slack > spec["cradle_mm"]:
        return FAILED, first, "placed-too-far"

    port.release()
    if port.sense().get("gripped"):
        return FAILED, first, "still-gripped"
    before, _, slack = look()
    if before is None:
        return FAILED, None, "lost-carrier"
    if slack > c["slack_share"] * spec["accept_mm"]:
        before, _, slack = look(c["more_reads"])
    def level_ok():
        """位移探头只读横向偏差，读不出载体是不是歪着坐住了，所以放行前要看第二个量。

        上界由穿刺定：载体高 50 mm，倾角 1.5° 就把孔心推出对中公差，所以这里也是
        「倾角的上界够不够低」，不是「看上去正不正」。
        """
        cap = spec.get("tilt_limit_deg")
        if not cap:
            return True, ""
        reads = [port.tilt_read()["tilt_deg"] for _ in range(9)]
        mid = sum(reads) / len(reads)
        sd = math.sqrt(sum((r - mid) ** 2 for r in reads) / (len(reads) - 1))
        if sd < 1e-12:
            return False, "tilt-sensor-flat"
        if mid + 2 * sd / math.sqrt(len(reads)) > cap:
            return False, "tilted"
        return True, ""

    # 松手就到位是常态，不需要抖。
    if before + slack <= spec["accept_mm"]:
        ok, why = level_ok()
        if not ok:
            return (UNCERTAIN if why.endswith("flat") else FAILED), before, why
        return DONE, before, ""

    for _ in range(c["tries"]):
        port.dither(spec["dither_force_n"], spec["seconds"])
        now, _, slack = look()
        if slack > c["slack_share"] * spec["accept_mm"]:
            # 探头噪声大就多读几次：不确定度按读数次数的平方根缩小。
            now, _, slack = look(c["more_reads"])
        if now is None:
            return FAILED, None, "lost-carrier"
        if now > before + c["reject_mm"] * spec["capture_mm"]:
            return FAILED, now, "pushed-out"
        # 判到位时把均值的不确定度算进去，不卡在判据线上。
        if now + slack <= spec["accept_mm"]:
            ok, why = level_ok()
            if not ok:
                return (UNCERTAIN if why.endswith("flat") else FAILED), now, why
            return DONE, now, ""
        if now > c["stall"] * before:
            return FAILED, now, "will-not-settle"
        before = now
    return FAILED, before, "will-not-settle"


def fetch(port, cfg=None):
    """从满架里取管再放回。目标管看上去正常不等于没出事：邻居要单独看一路。"""
    c = cfg or CFG["fetch"]
    spec = port.spec()

    def read(n=None):
        n = n or c["reads"]
        rows = [port.sense() for _ in range(n)]
        out = {}
        for key in ("width_mm", "height_mm"):
            vals = [r[key] for r in rows]
            mean = sum(vals) / n
            sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / (n - 1))
            out[key] = (mean, max(vals) - min(vals), 2 * sd / math.sqrt(n))
        return out

    before = read()
    if before["width_mm"][1] < 1e-9:
        return UNCERTAIN, None, "width-sensor-flat"
    port.grip()
    held = read()
    # 夹住了没有：开口应当回到标称管径附近。判的是「偏差的上界够不够小」。
    width, _, slack = held["width_mm"]
    if abs(width - spec["width_mm"]) - slack > c["grip_margin_mm"]:
        return FAILED, None, "not-gripped"

    # 孔位偏了，爪子是斜着夹上去的，会蹭伤管肩。目标管的开口读数看不出这一条，
    # 所以抬起来之前先把侧向力的上界卡住。
    sides = [port.side()["side_n"] for _ in range(c["reads"])]
    smid = sum(sides) / len(sides)
    ssd = math.sqrt(sum((v - smid) ** 2 for v in sides) / (len(sides) - 1))
    if ssd < 1e-12:
        return UNCERTAIN, None, "side-sensor-flat"
    if smid + 2 * ssd / math.sqrt(len(sides)) > spec["side_limit_n"]:
        return FAILED, smid, "slot-shifted"

    port.lift(spec["lift_mm"])
    up = read()
    # 管在爪子里滑：抬起来的高度对不上指令。
    if up["height_mm"][0] + up["height_mm"][2] < c["lift_share"] * spec["lift_mm"]:
        return FAILED, up["height_mm"][0], "slipped"

    # 邻居这一路必须在放回之前读：放回之后邻居掉回去就看不出来了。
    rises = [port.neighbours()["rise_mm"] for _ in range(c["reads"])]
    mid = sum(rises) / len(rises)
    sd = math.sqrt(sum((r - mid) ** 2 for r in rises) / (len(rises) - 1))
    if sd < 1e-12:
        return UNCERTAIN, None, "neighbour-sensor-flat"
    if mid + 2 * sd / math.sqrt(len(rises)) > spec["neighbour_limit_mm"]:
        return FAILED, mid, "neighbour-dragged"

    port.lower(spec["lift_mm"])
    port.release()
    back = read()
    if back["height_mm"][0] - back["height_mm"][2] > spec["slot_limit_mm"]:
        return FAILED, back["height_mm"][0], "not-returned"
    return DONE, back["height_mm"][0], ""


def lid(port, cfg=None):
    """撬开翻盖。过死点才算开：唯一直接的证据是松手等一会儿它不弹回来。"""
    c = cfg or CFG["lid"]
    spec = port.spec()

    def angles(n=None):
        n = n or c["reads"]
        rows = [port.angle() for _ in range(n)]
        out = {}
        for key in ("open_deg", "tube_rise_mm"):
            vals = [r[key] for r in rows]
            mean = sum(vals) / n
            sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / (n - 1))
            out[key] = (mean, max(vals) - min(vals), 2 * sd / math.sqrt(n))
        return out

    start = angles()
    if start["open_deg"][1] < 1e-9:
        return UNCERTAIN, None, "angle-sensor-flat"

    # 铰链要多大力，不撬是看不出来的。所以小步撬，每一步之后看这一步内的力峰值。
    # 关键是判「下一步会不会超」，不是「这一步超没超」：力是在一步当中涨上去的，
    # 等读数超了盖子已经坏了。所以按已经量到的「每度要多少力」外推下一步，算上读数
    # 自己的不确定度；眼看要超就把步子减半，减到迈不动了才判铰链太紧。
    # 掰坏铰链是换件不是重试，宁可停在门口。
    def peak_now():
        reads = [port.peak_force()["peak_n"] for _ in range(5)]
        mid = sum(reads) / len(reads)
        sd = math.sqrt(sum((r - mid) ** 2 for r in reads) / (len(reads) - 1))
        return mid, 2 * sd / math.sqrt(len(reads))

    step = c["step_deg"]
    peak, guard = peak_now()
    per_deg = 0.0
    moved = 0.0
    for _ in range(c["tries"]):
        while per_deg and peak + per_deg * step + guard > spec["force_limit_n"]:
            step /= 2.0
            if step < c["min_step_deg"]:
                return FAILED, peak, "hinge-too-stiff"
        port.pry(step)
        moved += step
        # 驱动顶到力限就停住了：这条比力读数直接，也不会误判。
        if port.blocked_read()["blocked"]:
            return FAILED, None, "hinge-too-stiff"
        got, guard = peak_now()
        if got > spec["force_limit_n"]:
            return FAILED, got, "hinge-too-stiff"
        # 每度要多少力：按量到的总涨幅除以撬过的总角度，比单步差分稳。
        # 取读数的上界来算，不取均值：外推用的斜率偏低，下一步就会撞上上限。
        per_deg = max(per_deg, (got + guard) / moved) if moved else per_deg
        peak = max(peak, got)
        now = angles()
        # 管被一起提起来：盖子的角度完全正常，所以这一路要单独看。
        rise, _, slack = now["tube_rise_mm"]
        if rise - slack > spec["tube_rise_limit_mm"]:
            return FAILED, rise, "tube-lifted"
        if now["open_deg"][0] - now["open_deg"][2] >= c["margin"] * spec["over_centre_deg"]:
            # 松手等一会儿。弹回去就是没过死点，不管读数多好看。
            port.hold(c["hold_s"])
            after = angles()
            if after["open_deg"][0] - after["open_deg"][2] < spec["over_centre_deg"]:
                return FAILED, after["open_deg"][0], "springs-back"
            return DONE, after["open_deg"][0], ""
    return FAILED, None, "will-not-open"


def press(port, cfg=None):
    """把翻盖压回去。判的是两边间隙里较大的那一边，不是平均值，也不是力曲线。"""
    c = cfg or CFG["press"]
    spec = port.spec()

    def worst(n=None):
        """两边分开读，取较大的一边，并把均值的不确定度算进去。"""
        n = n or c["reads"]
        rows = [port.gap() for _ in range(n)]
        out = []
        for key in ("near_mm", "far_mm"):
            vals = [r[key] for r in rows]
            mean = sum(vals) / n
            sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / (n - 1))
            out.append((mean, max(vals) - min(vals), 2 * sd / math.sqrt(n)))
        big = max(out, key=lambda t: t[0])
        flat = all(t[1] < 1e-9 for t in out)
        return big[0], big[2], flat

    gap, slack, flat = worst()
    if flat:
        return UNCERTAIN, None, "gap-sensor-flat"

    force = c["start_share"] * spec["force_limit_n"]
    capped = False
    for _ in range(c["tries"]):
        # 压不上就停，不是加力加到压坏为止。盖子能承受的力是上限，不是预算，
        # 所以最后一次按上限压，压到上限还扣不上就是扣不上。
        if force > spec["force_limit_n"]:
            if capped:
                return FAILED, gap, "not-latched"
            force, capped = spec["force_limit_n"], True
        port.push(force)
        gap, slack, flat = worst()
        if flat:
            return UNCERTAIN, None, "gap-sensor-flat"
        # 放行判的是「较大一边的间隙上界够不够小」，压歪的那种平均值正常但这一边超标。
        if gap + slack <= spec["gap_limit_mm"]:
            return DONE, gap, ""
        force += c["step_share"] * spec["force_limit_n"]
    return FAILED, gap, "not-latched"


def fixture(port, cfg=None):
    """接触之前核对装具有没有移位。判的是基准标记偏差的上界。"""
    c = cfg or CFG["fixture"]
    spec = port.spec()
    def look(n):
        rows = [port.look() for _ in range(n)]
        if not all(r["mark_seen"] for r in rows):
            return None, 0.0, "mark-not-seen"
        vals = [r["offset_mm"] for r in rows]
        mean = sum(vals) / n
        sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / (n - 1))
        if sd < 1e-12:
            return None, 0.0, "camera-flat"
        return mean, 2 * sd / math.sqrt(n), ""

    mean, slack, why = look(c["reads"])
    if why:
        return UNCERTAIN, None, why
    # 相机噪声大的时候，一个读数的上界撑不住判据，但多读几次可以：不确定度按次数的平方根缩小。
    # 所以噪声大本身不该让它拒判，读不够次数才该。
    if slack > c["slack_share"] * spec["shift_limit_mm"]:
        mean, slack, why = look(c["more_reads"])
        if why:
            return UNCERTAIN, None, why
    if mean + slack > spec["shift_limit_mm"]:
        return FAILED, mean, "fixture-shifted"
    return DONE, mean, ""


def tip(port, cfg=None):
    """查残留、换件、再查。换完必须有一路独立证据说新件装到位了。

    机械臂线踩过的坑：天平有固定偏置时，残留读数永远偏低，查多少次都查不出来。
    所以这里先问「这个读数本身可不可信」——拿已知质量比过才比残留。

    放行的含义是「没有粗残留」，不是「干净」。器件库对过口径：称量判据 0.02 mg
    对 2 µL 模板步相当于 1% 携带，而 qPCR 能检出个位数拷贝，所以这一路够不到洁净度。
    按本线一贯的判法——放行问的是「异常量的上界够不够低」——这里的上界压根不够低，
    所以它不能充当洁净度证据；携带要靠设计保证。数值连同这条下限一起交出去。
    """
    c = cfg or CFG["tip"]
    spec = port.spec()

    def residue():
        vals = [port.weigh()["mg"] for _ in range(c["reads"])]
        mean = sum(vals) / len(vals)
        sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / (len(vals) - 1))
        if sd < 1e-12:
            return None, 0.0, "balance-flat"
        return mean - spec["tare_mg"], 2 * sd / math.sqrt(len(vals)), ""

    # 先问天平本身准不准，再问残留多少。固定偏置把残留读低的时候，残留读数本身
    # 一点异常都看不出来（机械臂线 1,000 次一次没查出来），所以必须拿已知质量去比。
    known = [port.check_weight()["mg"] for _ in range(c["reads"])]
    kmid = sum(known) / len(known)
    ksd = math.sqrt(sum((v - kmid) ** 2 for v in known) / (len(known) - 1))
    if ksd < 1e-12:
        return UNCERTAIN, None, "balance-flat"
    bias = kmid - spec["check_mass_mg"]
    kslack = 2 * ksd / math.sqrt(len(known))
    # 偏置的上界要小于残留判据，否则「干净」这个结论本身站不住。
    if abs(bias) - kslack > c["bias_share"] * spec["residue_limit_mg"]:
        return UNCERTAIN, bias, "balance-biased"

    def verdict(value):
        """把「本技能管不到哪里」一并交给上层，免得它被当成洁净度证据。"""
        return DONE, {"residue_mg": value, "floor_mg": spec["floor_mg"],
                      "bounds_carryover": spec["bounds_carryover"]}, ""

    first, slack, why = residue()
    if why:
        return UNCERTAIN, None, why
    if first + slack <= spec["residue_limit_mg"]:
        return verdict(first)

    for _ in range(min(c["swaps"], spec["max_swaps"])):
        port.swap()
        if not port.seated()["seated"]:
            return FAILED, None, "tip-not-seated"
        now, slack, why = residue()
        if why:
            return UNCERTAIN, None, why
        if now + slack <= spec["residue_limit_mg"]:
            return verdict(now)
    return FAILED, now, "still-dirty"


POLICIES = {f.__name__: f for f in (pierce, level, meter, mix, thermal, rinse, seal, curve, seat,
                                    fetch, lid, press, fixture, tip)}
