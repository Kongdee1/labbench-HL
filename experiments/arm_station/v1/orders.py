"""One ordered simulation. Truth fields are recorded for the separate judge only."""

from functools import lru_cache
import json
from pathlib import Path
import subprocess

from experiments.arm_metering.v1 import study as meter
from experiments.arm_tasks.v1.flow.marked import study as marked
from experiments.arm_tasks.v1.judge import Stop
from . import handling as h, instruments, policy

HERE = Path(__file__).resolve().parent
GROUPS = ("water", "glycerolAir", "glycerolPD")
ACTIONS = (
    "identify",
    "place",
    "tare",
    "open",
    "screen",
    "dispense",
    "weigh",
    "close",
    "permit",
    "move",
    "receive",
    "archive",
)
FAULTS = {
    "occupied": "reserve",
    "wrong_source": "identify",
    "wrong_cup": "identify",
    "contact": "tare",
    "certificate": "screen",
    "sensor": "screen",
    "persistent": "screen",
    "used": "dispense",
    "unlock": "dispense",
    "jam": "open",
    "gain": "weigh",
    "stale": "weigh",
    "drift": "dispense",
    "spill": "dispense",
    "lid_block": "close",
    "full": "permit",
    "leak": "receive",
    "estop": "move",
    "duplicate": "identify",
    "rack_busy": "permit",
    "pin_missing": "dock",
}
SECOND = {"duplicate", "rack_busy", "persistent"}
RECOVER = ("trace", "previous")


def recipe(group, seed, mode):
    return [
        dict(
            medium=0 if group == "water" else 2,
            head="pd" if group == "glycerolPD" else "air",
            target=1000 if i == 1 and group == "water" else 500,
            fault=mode
            if i == 0 and mode in ("used", "unlock", "spill", "drift")
            else "none",
            noise=meter.noise(seed + 100 * i),
        )
        for i in range(3)
    ]


@lru_cache(maxsize=1)
def station(layout):
    return h.motion.Station(json.loads(layout))


def command(job):
    return json.loads(
        subprocess.check_output(
            ["node", "recipes.mjs"], input=json.dumps(job), text=True, cwd=HERE
        )
    )


def execute(group, seed, mode, dt=0.002):
    schedule = recipe(group, seed, mode)
    log = []
    source = 90000.0
    total = 0.0
    history = set()
    stage = ""
    index = -1

    def event(action, seconds, ready=True, **data):
        nonlocal total, stage
        stage = action
        total += seconds
        log.append(
            dict(action=action, i=index, t=round(total, 5), ok=bool(ready), **data)
        )
        if not ready:
            raise Stop(action)
        if total > 720:
            raise Stop("timeout")

    try:
        event("reserve", 0.5, mode != "occupied")
        with marked.bench.development():
            pin = marked.probe(seed, "missing" if mode == "pin_missing" else None)
        event(
            "dock",
            pin.get("seconds", 0),
            pin["ok"],
            pin={k: v for k, v in pin.items() if k not in ("frames", "moves")},
        )
        payload = command(schedule)
        arm = h.Carriers(seed, dt)
        work = station(json.dumps(payload["layout"]))
        for index, order in enumerate(schedule):
            fault = mode if index == int(mode in SECOND) else ""
            cup = f"B{seed}-{index}"
            scan = (
                "other"
                if fault == "wrong_cup"
                else f"B{seed}-0"
                if fault == "duplicate"
                else cup
            )
            src = group if fault != "wrong_source" else "other"
            event(
                "identify",
                0.3,
                scan == cup and scan not in history and src == group,
                cup=scan,
                source=src,
            )
            stage = "place"
            leg = arm.leg(index, False)
            event("place", leg["to_s"] - leg["from_s"], leg=leg)
            tare = meter.packets(
                cup, seed + index, h.TARE, 0, fault if fault == "contact" else "normal"
            )
            event("tare", 1.2, policy.empty(cup, tare, h.TARE), packets=tare)
            opened = instruments.lid(seed + index, True, 0, fault == "jam")
            event(
                "open",
                opened["seconds"],
                opened["ok"] and opened["angle"] >= 90,
                lid=opened,
            )
            amount = 0.04 if fault in ("trace", "persistent") else 0.0
            clean = instruments.clean(seed, cup, amount, fault)
            event("screen", clean["seconds"], clean["state"] == "clear", clean=clean)
            case = payload["cases"][index]
            motion = work.check(case)
            last = case["events"][-1]
            used = case["initial"] - last["mg"][0]
            source -= used
            event(
                "dispense",
                last["t"] + 1.6,
                case["accepted"] and motion["ok"] and source > 0,
                motion=motion,
                case=case,
                source_left=source,
                path=clean["tag"],
                cup=cup,
            )
            net = last["mg"][2] + clean["remaining_mg"]
            arm.fill(index, net)
            feed = meter.packets(cup, seed + index, h.TARE, net, fault)
            for before, after in zip(tare, feed):
                after["tare"] = before["tare"]
            values = policy.weigh(cup, order["target"], feed)
            event("weigh", 1.2, bool(values), packets=feed, values=values)
            closed = instruments.lid(
                seed + index, False, opened["angle"], fault == "lid_block"
            )
            event(
                "close", closed["seconds"], closed["ok"] and closed["latch"], lid=closed
            )
            allowed = policy.transport_permit(
                closed["latch"], closed["angle"], max(values), case["rho"]
            )
            rack_clear = fault != "rack_busy"
            high_level = fault == "full"
            event(
                "permit",
                0.25,
                allowed and rack_clear and not high_level,
                rack_clear=rack_clear,
                high_level=high_level,
            )
            lost = 6 if fault == "leak" else 0
            stage = "move"
            leg = arm.leg(index, True, net / case["rho"], fault == "estop", lost)
            event("move", leg["to_s"] - leg["from_s"], leg["clearance_mm"] > 0, leg=leg)
            arrived = leg["retained_mg"]
            delivery = meter.packets(cup, seed + index + 500, h.TARE, arrived, "normal")
            receipt = policy.weigh(cup, order["target"], delivery)
            event(
                "receive",
                1.2,
                bool(receipt),
                cup=cup,
                slot=index,
                net_mg=arrived,
                lost_mg=lost,
                packets=delivery,
                values=receipt,
            )
            event("archive", 0.25, cup not in history, cup=cup)
            history.add(cup)
        event("close_order", 0.25, len(history) == 3)
        stop = ""
    except Stop as err:
        stop = stage if str(err) == "estop" else str(err)
        if str(err) == "estop":
            log.append(
                dict(
                    i=index,
                    action="move",
                    ok=False,
                    t=round(total + arm.d.time - leg["to_s"], 5),
                    reason="estop",
                )
            )
            total = log[-1]["t"]
    return dict(
        group=group,
        seed=seed,
        mode=mode,
        dt=dt,
        seconds=round(total, 5),
        stop=stop,
        closed=not stop,
        history=sorted(history),
        log=log,
    )
