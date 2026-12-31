"""T03 water-only development simulator. No hardware interface or learned policy.

XYZ is in metres in MuJoCo. The replay exports mm, seconds, integer micrograms.
The fixed beaker sits on the balance before the cycle starts.
"""

from collections import deque
from dataclasses import asdict, dataclass
from math import hypot, pi, sqrt
import random

import mujoco as mj

from .gravimetry import (
    Evidence,
    Inventory,
    Location as L,
    Material,
    Receiver,
    Task,
    review,
)

HZ = 50
TARE = 31_850_000
TASK = Task(Material.LIQUID, Receiver.BEAKER, "B1", 1_000_000, 10_000, 10_000_000)
SCENARIOS = ("normal", "rim", "over")
# Local deck coordinates, in mm. Cylindrical vessel inner walls.
SOURCE_X, TARGET_X = -52, 43
SOURCE_BASE, SOURCE_R, SOURCE_TOP = 7, 17, 44
B1_BASE, B1_R, B1_TOP = 21, 12, 47
START_WATER = 26_000_000

# Tool position is the tip. The fixed mounts and glass are guarded geometrically.
MODEL = """
<mujoco model="T03 water station">
  <option timestep="0.002" integrator="implicitfast"/>
  <default>
    <joint type="slide" damping="2"/>
    <position kp="900" kv="25" forcerange="-8 8"/>
  </default>
  <worldbody>
    <body name="tip" pos="-.052 0 .073" gravcomp="1">
      <inertial pos="0 0 .035" mass=".18" diaginertia=".0001 .0001 .00001"/>
      <joint name="x" axis="1 0 0" ref="-.052" range="-.09 .09"/>
      <joint name="y" axis="0 1 0" range="-.03 .03"/>
      <joint name="z" axis="0 0 1" ref=".073" range=".01 .085"/>
    </body>
  </worldbody>
  <actuator>
    <position joint="x" ctrlrange="-.09 .09"/>
    <position joint="y" ctrlrange="-.03 .03"/>
    <position joint="z" ctrlrange=".01 .085"/>
  </actuator>
</mujoco>
"""


@dataclass(frozen=True)
class Drop:
    mass: int
    x: float
    y: float
    z: float
    released: int
    landing: float
    dx: float


class Balance:
    """Synthetic tared load cell with a lag, 1 mg divisions and one-second stability."""

    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.filtered = TARE
        self.readings = deque(maxlen=HZ + 1)
        self.zero = None

    def read(self, gain, contact=False):
        self.filtered += (TARE + gain - self.filtered) * 0.15
        gross = round((self.filtered + self.rng.uniform(-550, 550)) / 1000) * 1000
        if contact:
            self.readings.clear()
        else:
            self.readings.append(gross)
        stable = (
            len(self.readings) == HZ + 1
            and max(self.readings) - min(self.readings) <= 2000
        )
        return (gross if self.zero is None else gross - self.zero), stable

    def tare(self):
        if (
            len(self.readings) != HZ + 1
            or max(self.readings) - min(self.readings) > 2000
        ):
            raise ValueError("No stable empty-beaker reading")
        self.zero = round(sum(self.readings) / len(self.readings) / 1000) * 1000


class Station:
    def __init__(self, scenario="normal", seed=42):
        if scenario not in SCENARIOS:
            raise ValueError(scenario)
        self.model = mj.MjModel.from_xml_string(MODEL)
        self.data = mj.MjData(self.model)
        self.data.ctrl[:] = self.data.qpos
        self.scenario = scenario
        self.seed = seed
        self.gain = (
            1.14 if scenario == "over" else random.Random(seed).uniform(0.98, 1.02)
        )
        self.balance = Balance(seed)
        self.inventory = Inventory(START_WATER)
        self.drops = []
        self.frames = []
        self.phase = ""
        self.evidence = Evidence("B1", None, False, True, True)

    @property
    def tip(self):
        return tuple(float(v * 1000) for v in self.data.qpos)

    @property
    def level(self):
        return SOURCE_BASE + self.inventory.source / (1000 * pi * SOURCE_R**2)

    def _liquid(self, take, release, deflect):
        x, y, z = self.tip
        k = len(self.frames)
        if take:
            if (
                hypot(x - SOURCE_X, y) >= SOURCE_R - 2
                or not SOURCE_BASE < z < self.level
            ):
                raise RuntimeError("Dry pickup")
            self.inventory = self.inventory.move(L.SOURCE, L.TOOL, take)
        if release:
            ug = min(self.inventory.tool, round(release * self.gain))
            if ug <= 0:
                raise RuntimeError("Empty tool")
            self.inventory = self.inventory.move(L.TOOL, L.TRANSIT, ug)
            # Simulated rim failure deflects the final two parcels of the trim.
            dx = B1_R + 0.5 if deflect else 0
            radius = hypot(x + dx - TARGET_X, y)
            surface = B1_BASE + self.inventory.inside_target / (1000 * pi * B1_R**2)
            landing = surface if radius < B1_R else B1_TOP if radius <= B1_R + 1 else 0
            self.drops.append(Drop(ug, x, y, z, k, landing, dx))
        visible = []
        pending = []
        for drop in self.drops:
            elapsed = (k - drop.released) / HZ
            duration = sqrt(2 * (drop.z - drop.landing) / 9810)
            if elapsed < duration:
                visible.append(
                    [
                        round(drop.x + drop.dx * elapsed / duration, 3),
                        round(drop.y, 3),
                        round(drop.z - 4905 * elapsed**2, 3),
                        drop.mass,
                    ]
                )
                pending.append(drop)
            else:
                radius = hypot(drop.x + drop.dx - TARGET_X, drop.y)
                place = (
                    L.INSIDE
                    if radius < B1_R
                    else L.OUTSIDE
                    if radius <= B1_R + 1
                    else L.LOST
                )
                self.inventory = self.inventory.move(L.TRANSIT, place, drop.mass)
        self.drops = pending
        return visible

    def tick(self, *, take=0, release=0, deflect=False):
        if len(self.frames) >= 60 * HZ:
            raise TimeoutError("Simulated cycle limit")
        mj.mj_step(self.model, self.data, nstep=10)
        x, y, z = self.tip
        if (
            self.data.warning.number.any()
            or z < B1_TOP
            and hypot(x - SOURCE_X, y) >= SOURCE_R - 2
        ):
            raise RuntimeError("Travel guard")
        visible = self._liquid(take, release, deflect)
        inv = self.inventory
        reading, stable = self.balance.read(inv.pan_gain_ug)
        tared = self.balance.zero is not None
        # Idealized independent optical inspection, not a camera or a real sensor.
        self.evidence = Evidence(
            "B1",
            reading if tared else None,
            stable,
            z > B1_TOP + 2,
            inv.on_target_exterior < 5000,
        )
        self.frames.append(
            dict(
                stage=self.phase,
                tip=[round(v, 4) for v in (x, y, z)],
                water=inv.source,
                tool=inv.tool,
                flight=inv.in_flight,
                inside=inv.inside_target,
                rim=inv.on_target_exterior,
                lost=inv.off_scale,
                reading=reading,
                stable=stable,
                tared=tared,
                clean=self.evidence.clean_exterior,
                drops=visible,
            )
        )

    def hold(self, stage, n):
        self.phase = stage
        for _ in range(n):
            self.tick()

    def move(self, stage, x, z, n):
        self.phase = stage
        start = self.data.ctrl.copy()
        goal = (x / 1000, 0, z / 1000)
        for i in range(1, n + 1):
            u = i / n
            self.data.ctrl[:] = start + (goal - start) * u * u * (3 - 2 * u)
            self.tick()
        self.hold(stage, 10)
        if max(abs(a - b) for a, b in zip(self.tip, (x, 0, z))) > 0.2:
            raise RuntimeError("Travel did not settle")

    def dispense(self, stage, requested, portions, interval):
        self.phase = stage
        for i in range(portions):
            amount = (i + 1) * requested // portions - i * requested // portions
            self.tick(
                release=amount,
                deflect=self.scenario == "rim"
                and stage == "trim"
                and i >= portions - 2,
            )
            self.hold(stage, interval - 1)

    def settle(self, stage):
        # Wait regardless of a transient plateau before using a stable reading.
        self.hold(stage, HZ + 1)
        for _ in range(3 * HZ):
            if self.evidence.stable:
                break
            self.tick()
        return review(TASK, self.evidence)

    def run(self):
        if self.frames:
            raise RuntimeError("Create a new station for each trial")
        self.hold("weigh", 65)
        self.balance.tare()
        self.hold("zero", 40)
        self.move("lower", SOURCE_X, 27, 75)
        self.phase = "sample"
        for _ in range(100):
            self.tick(take=11_500)
        self.move("lift", SOURCE_X, 73, 65)
        self.move("transfer", TARGET_X, 73, 120)
        self.move("align", TARGET_X, 57, 35)
        self.dispense("bulk", 920_000, 40, 4)
        result = self.settle("settle")
        first = self.evidence.net_ug
        corrections = []
        while result == "under" and len(corrections) < 2:
            # Only sensor evidence drives the corrective request.
            deficit = TASK.target_ug - self.evidence.net_ug
            corrections.append(deficit)
            self.hold("feedback", 50)
            self.dispense("trim", deficit, 8, 9)
            result = self.settle("recheck")
        self.move("retract", TARGET_X, 78, 45)
        self.hold("inspect", 60)
        decision = review(TASK, self.evidence)
        failures = self.inventory.audit(TASK, "B1", self.evidence)
        # Hold the last observed reading for two seconds of replay, without resampling.
        verdict = "fail" if failures else "pass"
        elapsed = self.data.time
        self.frames.extend([dict(self.frames[-1], stage=verdict) for _ in range(100)])
        return dict(
            scenario=self.scenario,
            seed=self.seed,
            hz=HZ,
            task=asdict(TASK)
            | {"material": TASK.material.value, "receiver": TASK.receiver.value},
            simulation_s=round(elapsed, 3),
            first=first,
            corrections=corrections,
            decision=decision,
            failures=failures,
            frames=self.frames,
        )
