"""Simulation boundary, state snapshots, interlocked linear motion and observation channels."""

from contextlib import contextmanager, ExitStack
from hashlib import sha256
from pathlib import Path
from random import Random
import subprocess
import sys
import json

from policies.capabilities_v1.core import invoke
from ..v1.judges import AUDIT

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
POLICY = ROOT / "policies/capabilities_v2/controller.py"
VERSIONS = {
    "fixed": (False, False),
    "timed": (True, False),
    "adaptive": (False, True),
    "combined": (True, True),
}


def wire(data):
    return json.dumps(
        data, separators=(",", ":"), allow_nan=False, ensure_ascii=False
    ).encode()


def fingerprint(data):
    return sha256(wire(data)).hexdigest()


@contextmanager
def channel(version):
    spaced, adapt = VERSIONS[version]
    config = dict(gain=0.55, threshold=85, compensation=1, spaced=spaced, adapt=adapt)
    with ExitStack() as stack:
        workers = {}

        def step(key, obs, factor=1):
            if key in AUDIT:
                return invoke(AUDIT[key], obs, {})
            scope = (
                "scale"
                if key.startswith(("CAL", "MASS"))
                else "volume"
                if key.startswith("VOL") or key == "compensate"
                else "device"
            )
            if scope not in workers:
                p = stack.enter_context(
                    subprocess.Popen(
                        [sys.executable, "-I", "-B", "-u", str(POLICY)],
                        cwd=POLICY.parent,
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                    )
                )
                stack.callback(p.stdin.close)
                workers[scope] = p
            p = workers[scope]
            p.stdin.write(wire([key, obs, {**config, "compensation": factor}]) + b"\n")
            p.stdin.flush()
            return json.loads(p.stdout.readline())

        yield step


class Stopped(Exception):
    pass


class Bench:
    def __init__(self, step, seed, job, fault="", missing="", sink=None):
        self.step = step
        self.r = Random(seed)
        self.serial = str(self.r.randrange(10000, 99999))
        self.order = "J" + self.serial
        self.item = "I" + self.serial
        self.lot = "L" + self.serial
        self.job = job
        self.unit = "U" + self.serial
        self.fault = fault
        self.missing = missing
        self.trace = []
        self.state = {"order": self.order, "job": job, "held": False}
        self.trusted = {}
        self.sink = sink
        self.tick = 0

    def defect(self, key):
        return self.fault == key

    def command(self, key, **obs):
        if self.state["held"]:
            raise RuntimeError("inhibited")
        reply = self.step(key, obs)
        if "change" not in reply:
            raise RuntimeError((key, reply))
        return reply

    def check(self, key, /, *, factor=1, **obs):
        if self.state["held"]:
            raise RuntimeError("inhibited")
        # Only surface the selected sensor fields, never the job object.
        if self.missing == key:
            obs.pop(next(iter(obs)))
        reply = self.step(key, obs, factor)
        if "error" in reply:
            raise RuntimeError((key, reply))
        self.tick += 1
        event = dict(
            index=len(self.trace), clock=self.tick, id=key, inputs=obs, out=reply
        )
        if "stop" in reply:
            self.state.update(
                held=True, inhibited=True, halted=key, reason=reply["stop"]
            )
            if self.job in ("room", "recovery"):
                self.state["braked"] = True
        else:
            self.trusted[key] = reply["change"]
        event["plant"] = self.state
        # Freeze observations as well as physical state. Slots and hole maps are reused.
        event = json.loads(wire(event))
        self.trace.append(event)
        if self.sink:
            self.sink(event)
        if "stop" in reply:
            raise Stopped
        return reply

    def axis(self, name, goal, speed, *, jam=False):
        # First-order drive in mm, 20 ms increments. An encoder follows the
        # actual slider. A blockage cuts power on contact with the hard stop.
        pos = self.state.get(name, 0.0)
        start = pos
        step = self.command("move", position=pos, target=goal, limit=speed * 0.02)[
            "value"
        ]
        points = [pos]
        loads = [0.0]
        v = 0
        resistance = self.r.uniform(0.7, 1.3)
        for _ in range(300):
            v += 0.45 * (step - v)
            if jam and abs(pos - start) >= 0.4 * abs(goal - start):
                points.append(pos)
                loads.append(12)
                self.tick += 1
                break
            if abs(goal - pos) <= abs(v):
                pos = goal
            else:
                pos += v
            self.tick += 1
            points.append(pos)
            loads.append(resistance + abs(v))
            if pos == goal:
                break
        self.state[name] = pos
        return dict(readings=points, forces=loads, arrived=pos == goal)

    def snapshot(self):
        return json.loads(wire(self.state))
