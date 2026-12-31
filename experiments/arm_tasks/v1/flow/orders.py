"""Serial mixed bench. Station fixtures own their local physics and do not move the arm."""

from random import Random
from math import dist, isfinite

from experiments.p0.v1 import bench, rack, orders
from experiments.p0.v1.policies import markers, receipt
from experiments.p1.v1 import mass, device
from experiments.p1.v1.policies import adaptive
from .arm import Transfer, SITES
from ..policy import guard

BLOCK = dict(
    occupied="issue",
    gain="mass",
    light="mass",
    door_block="device",
    hard_seat="device",
    relock="device",
    full="scan",
    moved="scan",
)
LAYOUTS = ("fixed", "shift", "swap")


def pick_home(frames):
    """Two complete, fresh and consistent packets, with B still holding the box."""
    if len(frames) != 2:
        return None
    previous = None
    for tick, frame in enumerate(frames, 1):
        if (
            not frame
            or frame["tick"] != tick
            or frame["epoch"] != 1
            or frame["occupied"] != ["B"]
            or frame["reserved"]
        ):
            return None
        xy = frame["xy"]
        if set(xy) != set("ABC") or dist(xy["B"], SITES[1][:2]) > 1:
            return None
        for name, (x, y) in xy.items():
            if not (isfinite(x) and isfinite(y) and abs(x) <= 825 and 535 <= y <= 665):
                return None
            if previous and dist(previous[name], (x, y)) > 1:
                return None
            if any(
                other != name and abs(u - x) < 175 and abs(v - y) < 120
                for other, (u, v) in xy.items()
            ):
                return None
        previous = xy
    return tuple((x + y) / 2 for x, y in zip(frames[0]["xy"]["A"], previous["A"]))


def scan(arm, rng, layout):
    # Only move an empty pad while the arm is parked over B. Swap labels of identical empty pads.
    order = (2, 1, 0) if layout == "swap" else (0, 1, 2)
    if layout == "shift":
        arm.d.mocap_pos[0, 1] += rng.choice((-1, 1)) * rng.uniform(0.025, 0.045)
    frames = []
    for tick in (1, 2):
        xy = {
            name: [
                round(p * 1000 + rng.uniform(-0.25, 0.25), 3)
                for p in arm.d.mocap_pos[i, :2]
            ]
            for name, i in zip("ABC", order)
        }
        if layout == "moved" and tick == 2:
            xy["A"][0] += 12
        frames.append(
            dict(
                xy=xy,
                tick=tick,
                epoch=1,
                occupied=["A", "B"] if layout == "full" else ["B"],
                reserved=False,
            )
        )
    return order[0], frames


def pin(seed):
    return bench.do_dock(seed, "combined", "probe")


def p0(seed, name, fault):
    arm = Transfer(seed, 50000)
    actions = {
        "issue": lambda: arm.leg(1, SITES[1][:2]),
        "dock": lambda: pin(seed),
        "handle": lambda: rack.cycle(name, seed, markers.register),
        "return": lambda: arm.leg(0, SITES[0][:2]),
    }
    return orders.execute(
        seed, name, fault, receipt.decide, lambda event: actions[event]()
    )


def p1(seed, mode):
    rng = Random(seed)
    weight = mass.TARGET
    if mode == "light":
        weight -= rng.uniform(18, 46)
    if mode == "gain":
        weight /= 1.003
    index = LAYOUTS.index(mode) if mode in LAYOUTS else 0
    stages = {}

    def step(name, result):
        stages[name] = result
        return result["ok"]

    def stop(stage):
        return dict(stages=stages, closed=False, stop=stage)

    permit = guard(
        ready=True,
        estop=False,
        clear=mode != "occupied",
        identity="box",
        expected="box",
        fresh=True,
        mass_g=mass.TARGET / 1000,
    )
    if permit != "ok":
        step("issue", dict(ok=False, steps=0, reason=permit))
        return stop("issue")
    arm = Transfer(seed, weight)
    if not step("issue", arm.leg(1, SITES[1][:2])):
        return stop("issue")
    weigh = mode if mode in mass.FAULT else mass.GOOD[index]
    if not step("mass", mass.run(adaptive, seed, weigh, weight)):
        return stop("mass")
    if not step("pin", pin(seed)):
        return stop("pin")
    machine = mode if mode in device.FAULT else device.GOOD[index]
    if not step("device", device.run(adaptive, seed, machine)):
        return stop("device")
    slot, frames = scan(arm, rng, mode)
    home = pick_home(frames)
    if not step("scan", dict(ok=home is not None, frames=frames, home=home)):
        return stop("scan")
    if not step("return", arm.leg(slot, home)):
        return stop("return")
    return dict(stages=stages, closed=True, stop="")


def audit(result, mode):
    sequence = ["issue", "mass", "pin", "device", "scan", "return"]
    expected = BLOCK.get(mode, "")
    required = sequence[: sequence.index(expected) + 1] if expected else sequence
    stages = result["stages"]
    if (
        list(stages) != required
        or result["stop"] != expected
        or result["closed"] != (not expected)
    ):
        return False
    for name, data in stages.items():
        if bool(data["ok"]) != (name != expected):
            return False
        if (
            name == "issue"
            and mode == "occupied"
            and (data["steps"] or data["reason"] != "interlock")
        ):
            return False
        if (
            name == "mass"
            and data["ok"]
            and (
                abs(data["true_mg"] - mass.TARGET) > 10
                or len(data["net_mg"]) != 2
                or any(abs(x - mass.TARGET) > 10 for x in data["net_mg"])
            )
        ):
            return False
        if name == "device":
            if (
                data["violation"]
                or data["peak_N"] > 12
                or data.get("cap", {}).get("peak_N", 0) >= 30
            ):
                return False
            if expected == "device" and (
                data["stage"] != device.BLOCK[mode]
                or data["reason"]
                != {
                    "door_block": "obstruction",
                    "hard_seat": "not_latched",
                    "relock": "no_ack",
                }[mode]
            ):
                return False
            if data["ok"] and (
                not data["locked"]
                or any(data["pos_mm"].values())
                or [e["stage"] for e in data["log"]]
                != ["open", "extend", "retract", "close"]
                or data["cap"]["stop"] != "ok"
                or not data["cap"]["closed"]
                or data["cap"]["min_away_deg"] < 90
                or data["cap"]["final_deg"] >= 1
            ):
                return False
        if name == "return" and data["from_s"] != stages["issue"]["to_s"]:
            return False
    return True
