"""对照组：固定程序。按标称值走完，只做最基本的阈值检查，代表常见的脚本写法。"""

DONE, FAILED, UNCERTAIN = "done", "failed", "uncertain"


def pierce(port, cfg=None):
    for _ in range(22):  # 从 -4 mm 走到 +7 mm
        port.move(0.5)
        if port.sense()["force_n"] > 7.0:
            return FAILED, None, "over-force"
    return DONE, 7.0, ""


def level(port, cfg=None):
    for _ in range(135):
        s = port.sense()
        if s["signal"] > 0.3:
            return DONE, s["h_mm"], ""
        port.move(-0.1)
    return FAILED, None, "no-level"


def meter(port, cfg=None):
    goal = port.order()["target_ul"]
    for direction, place in ((1, None), (-1, "receiver")):
        if place:
            port.enter()
        for _ in range(20):
            port.drive(direction * (goal + 0.22) / 2.0, 0.1)
        for _ in range(4):
            port.drive(0.0, 0.5)
        if abs(port.sense()["kpa"]) > 20:
            return FAILED, None, "pressure"
    port.leave()
    return DONE, goal, ""


def mix(port, cfg=None):
    for _ in range(30):
        port.spin(0.7, 2.0)
    return DONE, None, ""


def thermal(port, cfg=None):
    job = port.targets()
    for goal in job["setpoints_c"]:
        held = 0
        for _ in range(240):
            block = port.sense()["block_c"]
            if block is None:
                continue
            port.heat(0.3 * (goal - block) + 0.0035 * (goal - 25), 0.5)
            held = held + 1 if abs(goal - block) < 0.5 else 0
            if held >= 90:
                break
        else:
            return FAILED, None, "not-reached"
    return DONE, None, ""


def rinse(port, cfg=None):
    for _ in range(10):
        port.wash()
    return DONE, None, ""


def seal(port, cfg=None):
    port.charge()
    port.wait(10.0)
    port.wait(10.0)
    first = port.sense()["kpa"]
    port.wait(10.0)
    drop = (first - port.sense()["kpa"]) / 10.0
    return (DONE, drop, "") if drop < 0.05 else (FAILED, drop, "leak")


def curve(port, cfg=None):
    data = port.read()
    if any(v is None for v in data):
        return UNCERTAIN, None, "missing"
    base = sum(data[2:10]) / 8
    top = max(data)
    if top - base < 0.2:
        return DONE, None, ""
    line = base + 0.1 * (top - base)
    for i in range(1, 40):
        if data[i] > line >= data[i - 1]:
            return DONE, i + (line - data[i - 1]) / (data[i] - data[i - 1]), ""
    return UNCERTAIN, None, "no-crossing"


def seat(port, cfg=None):
    port.place(port.spec()["carrier"])
    return (DONE, 0.0, "") if port.sense()["down"] else (FAILED, None, "not-down")


POLICIES = {f.__name__: f for f in (pierce, level, meter, mix, thermal, rinse, seal, curve, seat)}
