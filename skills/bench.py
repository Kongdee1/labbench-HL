"""设备适配层的仿真桩：把工单和现场状态翻译成各能力编号要的观测。

它替代真实设备，只提供技能被允许看到的字段，不透露仿真内部真值。
`faults` 用来在测试里注入故障，每一项对应一种现实里会发生的事。
"""

from .contract import Refused

CURVE = {
    "span": [1.0, 60.0],
    "slope": 0.5,
    "offset": 0.0,
    "combo": ["p20", "ch1", "tip20", "lot-7", "air"],
    "version": "cal-2027-01",
    "expires": 10_000,
}


class Bench:
    def __init__(self, order, faults=()):
        self.order = order
        self.faults = set(faults)
        self.clock = 100
        self.film = "septum-lot-7"
        self.registry = {}
        self.events = []
        self.closed = []
        self.receipts = {}
        self.wells = {
            well: {"sample": name, "volume_ul": 0.0, "sealed": True, "parts": {}}
            for name, well in order.bindings().items()
        }
        self.slots = {
            "cold-01": "mix-vessel",
            "prep-01": "free",
            "prep-holder": "free",
            "plate-home": order.plate,
            "device-01": "free",
        }
        self.locks = {"plate-home": order.order, "device-01": order.order}
        self.held = None

    # ---- 前置条件。技能在动手前问，答不出就是 refused ----

    def precondition(self, name, params):
        checks = {
            "carrier-known": lambda: params.get("carrier") in self.slots.values()
            or params.get("carrier") == self.order.plate,
            "target-free": lambda: self.slots.get(params.get("to_slot")) == "free",
            "well-of-order": lambda: params.get("well") in self.wells,
            "vessel-sealed": lambda: self.wells[params["well"]]["sealed"],
            "device-idle": lambda: self.slots.get("device-01") in ("free", None),
            "seat-free": lambda: self.slots.get(params.get("slot")) in ("free", None),
            "order-open": lambda: self.order.order not in self.closed,
            "plate-seated": lambda: self.slots.get("device-01") == self.order.plate
            or self.slots.get("prep-01") == self.order.plate,
            "filled": lambda: all(w["volume_ul"] > 0 for w in self.wells.values()),
        }
        check = checks.get(name)
        return bool(check and check())

    # ---- 观测 ----

    def id02(self, item, carrier, slot):
        quality = 0.7 if "unreadable-label" in self.faults else 0.98
        read = item if "wrong-id" not in self.faults else f"{item}-copy"
        return {
            "item": item,
            "carrier": carrier,
            "slot": slot,
            "reads": [[read, carrier, slot, quality, "frame-a"]],
        }

    def id03(self, target):
        occupancy = {k: ("free" if v == "free" else "busy") for k, v in self.slots.items()}
        if "occupied-target" in self.faults:
            occupancy[target] = "busy"
        return {
            "target": target,
            "occupancy": occupancy,
            "point": [0.0, 0.0],
            "others": [[40.0, 0.0, 10.0]],
            "radius": 8.0,
        }

    def id06(self, well, item):
        row, column = self.order.grid[well]
        cells = [["empty"] * self.order.columns for _ in range(self.order.rows)]
        cells[row][column] = item
        reversed_rack = "rack-reversed" in self.faults
        index = [row, column]
        return {
            "rack": self.order.plate,
            "mark": self.order.plate,
            "orientation": 180 if reversed_rack else 0,
            "well": index,
            "cells": cells,
            "item": item,
        }

    def pick04(self):
        offset = 2.5 if "misseated" in self.faults else 0.3
        return {
            "point": [0.0, 0.0],
            "seat": [offset, 0.0],
            "tilt": 0.4,
            "load": 1.0,
            "wall": False,
        }

    def pick06(self, item, from_slot, to_slot):
        spots = {from_slot: "empty", to_slot: item}
        return {
            "item": item,
            "from_slot": from_slot,
            "to_slot": to_slot,
            "spots": spots,
            "load": 1.0,
            "grip": False,
        }

    def vol01(self, source, destination, well, amount_ul, tolerance_ul):
        return {
            "source": source,
            "destination": destination,
            "well": well,
            "amount": amount_ul,
            "tolerance": tolerance_ul,
            "unit": self.order.unit,
        }

    def vol03(self, amount_ul):
        return {
            "level": [12.0, 12.05],
            "area": 80.0,
            "dead_ul": 20.0,
            "capacity_ul": 1000.0,
            "occupied_ul": 0.0,
            "amount_ul": amount_ul,
        }

    def vol02(self, amount_ul):
        return {
            "curves": [dict(CURVE)],
            "combination": list(CURVE["combo"]),
            "now": self.clock,
            "amounts": [amount_ul],
        }

    def vol06(self, ticks, receiver):
        return {
            "ticks": ticks,
            "curve": dict(CURVE),
            "now": self.clock,
            "signal": 0.2,
            "receiver": receiver,
            "scan": receiver if "wrong-receiver" not in self.faults else "other",
            "air_gap": "air-gap" in self.faults,
        }

    def deliver(self, well, amount_ul, part="mix"):
        """动作发生后，现场真正变了多少。故障在这里体现为少给。"""
        actual = amount_ul * (0.8 if "short-delivery" in self.faults else 1.0)
        state = self.wells[well]
        before = state["volume_ul"]
        state["volume_ul"] = before + actual
        state.setdefault("parts", {})
        state["parts"][part] = state["parts"].get(part, 0.0) + actual
        return before, before + actual

    def vol07(self, well, before, after, target_ul, tolerance_ul):
        loss, residual = 0.0, 0.0
        return {
            "destination": well,
            "actual": well,
            "initial_ul": before,
            "final_ul": after,
            "target_ul": target_ul,
            "tolerance_ul": tolerance_ul,
            "loss_ul": loss,
            "residual_ul": residual,
            "in_flight_ul": 0.0,
            "debited_ul": after - before + loss + residual,
            "disposed": True,
            "violation": "tip-violation" in self.faults,
        }

    def vol11(self, port, source, well, amount_ul):
        return {
            "port": port,
            "source": source,
            "receiver": well,
            "offset": 1.2 if "misaligned-port" in self.faults else 0.1,
            "record": [port, source, well, amount_ul],
            "closed": "open-path" not in self.faults,
            "collision": "collision" in self.faults,
        }

    def open09(self, well):
        return {
            "region": [well],
            "covered": [well],
            "after": [],
            "film": self.film,
            "receipt": self.film if "seal" not in self.faults else "unknown-film",
        }

    def mix01(self, cycles):
        phase = [360 * i for i in range(cycles + 1)]
        drive = [v + (0 if "stall" not in self.faults else 40) for v in phase]
        return {"phase": phase, "drive": drive, "clearance": [0.6]}

    def mix07(self, well):
        state = self.wells[well]
        parts = state.get("parts") or self.order.recipe(state["volume_ul"])
        return {
            "components": {k: v for k, v in parts.items() if v > 0},
            "reference": self.order.reference(well),
            "uniform": "not-uniform" not in self.faults,
        }

    def dev01(self, key, item, device):
        request = [item, device, self.order.order]
        return {
            "key": key,
            "request": request,
            "registry": dict(self.registry),
            "ack": [key, *request],
        }

    def dev04(self, setpoint, band, steps=4, step_s=30):
        drift = 3.0 if "temperature" in self.faults else 0.2
        samples = [
            [self.clock + i * step_s, setpoint + (drift if i == 1 else 0.1)]
            for i in range(steps)
        ]
        return {
            "samples": samples,
            "setpoint": setpoint,
            "start": samples[0][0],
            "finish": samples[-1][0],
            "max_step": step_s,
            "band": band,
        }

    def dev02(self, key, item, version, deadline=3600):
        done = "pending-device" not in self.faults
        events = [[key, item, version, "done" if done else "running", "raw-file", 900]]
        return {
            "key": key,
            "item": item,
            "version": version,
            "events": events,
            "deadline": deadline,
        }

    def dev03(self, item):
        released = "no-release" not in self.faults
        return {
            "item": item,
            "done": True,
            "frames": [[item, False, True], [item, released, True]],
            "budget": 2,
        }

    def readings(self):
        out = {}
        for index, well in enumerate(sorted(self.wells)):
            value = 24.0 + index
            if "blank-file" in self.faults:
                value = "missing"
            elif "missing-one" in self.faults and index == 0:
                value = "missing"
            out[well] = value
        return out

    def dev07(self, device, unit, values):
        wells = sorted(values)
        reported = wells if "swapped-well" not in self.faults else sorted(self.wells)[:1]
        return {
            "binding": [self.order.order, device, unit, wells],
            "sample": [self.order.order, device, unit, reported],
            "raw": "cycle,well,signal\n1,A1,0.01\n",
            "values": dict(values),
        }

    def log02(self, device, version):
        binding = [self.order.order, device, self.order.target]
        return {
            "binding": binding,
            "completed": list(binding),
            "raw": "cycle,well,signal\n1,A1,0.01\n",
            "version": version,
        }

    def log01(self, item, home):
        return {
            "item": item,
            "home": home,
            "observed": [item, home],
            "order": self.order.order,
            "locks": dict(self.locks),
            "supported": True,
            "withdrawn": True,
        }

    def log04(self, required):
        pending = ["open-step"] if "pending-step" in self.faults else []
        receipts = {key: f"receipt-{index}" for index, key in enumerate(required)}
        return {
            "order": self.order.order,
            "required": list(required),
            "receipts": receipts,
            "pending": pending,
            "closed": list(self.closed),
        }

    def plan01(self):
        targets = [
            [well, "volume", "µL", self.order.amount_ul + self.order.template_ul]
            for well in sorted(self.wells)
        ]
        if not targets:
            raise Refused("plan:empty")
        return {
            "order": self.order.order,
            "revision": self.order.revision,
            "approved": self.order.revision if self.order.approved else -1,
            "targets": targets,
            "allowed": ["volume", "move", "archive"],
            "finish": "archive",
        }
