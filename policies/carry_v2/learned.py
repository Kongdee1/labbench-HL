"""带液搬运 v2。流程和放行判据与 v1 相同，只改接触仿真暴露出的两处。

一，起始夹力由 2.0 N 提到 4.6 N。v1 只按「不打滑」选夹力，杯子却会绕两指连线摆动，
   低摩擦时横移会把它甩斜。4.6 N 加 15% 余量后仍低于 6 N 硬限。
二，落座后、松爪前再看一次倾角和滑移。v1 走完横移就不再看，下降时甩斜的杯子会被放歪。
"""

from policies.carry_v1 import learned as v1

CFG = {**v1.CFG, "grip_n": 4.6, "grip_step": 1.0, "land_tilt_deg": 1.0, "land_slip_mm": 0.5}


class Landing:
    """只多拦一道：lower() 的读数不合格就停，不松爪。其余方法原样转发。"""

    def __init__(self, port, cfg):
        self._port, self._cfg = port, cfg
        self._before = None

    def __getattr__(self, name):
        return getattr(self._port, name)

    def go(self, accel, speed):
        self._before = [self._port.advance(0.01)["slip_mm"] for _ in range(4)]
        return self._port.go(accel, speed)

    def lower(self):
        s = self._port.lower()
        if abs(s["tilt_deg"]) > self._cfg["land_tilt_deg"]:
            raise v1.Stop(v1.FAILED, "landed-tilted")
        if s["slip_mm"] - sum(self._before) / 4 > self._cfg["land_slip_mm"]:
            raise v1.Stop(v1.FAILED, "landed-slipped")
        return s


def carry(port, cfg=None):
    c = {**CFG, **(cfg or {})}
    return v1.carry(Landing(port, c), c)


POLICIES = {"carry": carry}
