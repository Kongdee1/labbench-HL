"""对照：按机械臂整站 v1 的现有规则走。

夹力固定 4 N，空位只在出发前看一次，盖只看锁扣与盖角 ≤1°，到站后按「与目标相差 ±0.2% 以内」放行，
不和出发时的读数比较。两路各取稳定后的均值，参考砝码差超过 2 mg 就拒绝（按本装置的砝码）。
"""

DONE, FAILED, UNCERTAIN = "done", "failed", "uncertain"


def _mean(port, station, what=None):
    if what and not port.load(station, what)["ok"]:
        return None
    for _ in range(10):
        port.read(station)
    rows = [port.read(station) for _ in range(12)]
    return [sum(r[i] for r in rows) / 12 for i in (0, 1)]


def carry(port, cfg=None):
    job = port.job()
    if job["net_mg"] / job["rho"] > job["max_volume_ul"]:
        return FAILED, None, "overfull"
    if port.scan() != job["cup"]:
        return FAILED, None, "identity"
    zero, ref = _mean(port, "to", "empty"), _mean(port, "to", "ref")
    if ref is None:
        return UNCERTAIN, None, "no-reference"
    if any(abs(r - z - job["reference_mg"]) > 2 for r, z in zip(ref, zero)):
        return UNCERTAIN, None, "reference"
    lid = port.lid()
    if not lid["latch"] or abs(lid["angle_deg"]) > 1 or port.slot()["occupied"]:
        return FAILED, None, "permit"
    port.squeeze(4.0)
    port.lift(16.0)
    port.go(0.2, 600.0)
    for _ in range(600):
        s = port.advance(0.05)
        if s["halt"]:
            return FAILED, None, "halt"
        if s["left_mm"] <= 0:
            break
    port.lower()
    port.release()
    if port.scan() != job["cup"]:
        return FAILED, None, "identity"
    net = [g - z - job["tare_mg"] for g, z in zip(_mean(port, "to"), zero)]
    if any(abs(v - job["net_mg"]) > job["loss_limit_mg"] for v in net):
        return UNCERTAIN, None, "delivery"
    return DONE, {"net_mg": sum(net) / 2}, ""


POLICIES = {"carry": carry}
