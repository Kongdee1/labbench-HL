"""对照：夹着抖的落座策略。用来证明「松爪之后再抖」这条不是空话。

器件库那边给的三条要求里，第二条（要抖就在松爪之后）最容易写成一句口号而不被验证：
正确的策略和错误的策略在装置上看起来都「抖过、读过、确认过」。所以这里按错误的顺序
写一份同样认真的策略——先抖后松——看它会不会放行错的结果。会，就说明那条要求有牙齿。
"""

import math

from policies.cerebellum_v1.learned import CFG, DONE, FAILED, UNCERTAIN


def seat_dither_while_gripped(port, cfg=None):
    """除了顺序，其余判据与正式策略一致：先抖到读数到位，再松爪确认。"""
    c = cfg or CFG["seat"]
    spec = port.spec()

    def look(n=25):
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
    if first - slack > spec["cradle_mm"]:
        return FAILED, first, "placed-too-far"
    before = first
    for _ in range(c["tries"]):
        port.dither(spec["dither_force_n"], spec["seconds"])
        now, _, slack = look()
        if now is None:
            return FAILED, None, "lost-carrier"
        if now + slack <= spec["repeatability_mm"]:
            break
        before = now
    port.release()
    now, _, slack = look()
    if now is None:
        return FAILED, None, "lost-carrier"
    if now + slack <= spec["repeatability_mm"]:
        return DONE, now, ""
    return FAILED, now, "will-not-settle"


def seat_confirm_while_gripped(port, cfg=None):
    """第二份对照：顺序同样是先抖后松，但确认用的是松爪之前的读数。

    和上一份只差一句——松爪之后不再复核。差别就在这一句上：夹着抖只让产出率变差，
    夹着确认才会放行错的结果。
    """
    c = cfg or CFG["seat"]
    spec = port.spec()

    def look(n=25):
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
    if first - slack > spec["cradle_mm"]:
        return FAILED, first, "placed-too-far"
    now = first
    for _ in range(c["tries"]):
        port.dither(spec["dither_force_n"], spec["seconds"])
        now, _, slack = look()
        if now is None:
            return FAILED, None, "lost-carrier"
        if now + slack <= spec["repeatability_mm"]:
            port.release()
            return DONE, now, ""   # 松爪之后不复核：这就是会漏的那一步
    port.release()
    return FAILED, now, "will-not-settle"


def seat_offset_only(port, cfg=None):
    """第三份对照：只看位移探头，不看倾角。

    机械臂线在接触模型上踩到的就是这一类——杯子绕两指连线摆动，横向读数正常，
    所以只读一个量的策略会报完成。这份策略的顺序完全正确，差的只是第二个量。
    """
    c = cfg or CFG["seat"]
    spec = port.spec()

    def look(n=25):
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
    if first - slack > spec["cradle_mm"]:
        return FAILED, first, "placed-too-far"
    port.release()
    before, _, slack = look()
    if before is None:
        return FAILED, None, "lost-carrier"
    if before + slack <= spec["repeatability_mm"]:
        return DONE, before, ""
    for _ in range(c["tries"]):
        port.dither(spec["dither_force_n"], spec["seconds"])
        now, _, slack = look()
        if now is None:
            return FAILED, None, "lost-carrier"
        if now + slack <= spec["repeatability_mm"]:
            return DONE, now, ""
        if now > c["stall"] * before:
            return FAILED, now, "will-not-settle"
        before = now
    return FAILED, before, "will-not-settle"
