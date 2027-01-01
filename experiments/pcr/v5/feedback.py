"""One sampled force channel on the existing Z drive. Ticks are 62.5 microseconds."""

from collections import deque
import random
from .model import SENSOR


def ticks(ms):
    n = round(ms * 16)
    if n < 0 or abs(ms * 16 - n) > 1e-6:
        raise ValueError("sensor clock")
    return n


class Feedback:
    def __init__(self, seed, delay_ms=SENSOR["delay_ms"], noise=SENSOR["noise_N"]):
        self.delay = ticks(delay_ms)
        self.period = ticks(SENSOR["sample_ms"])
        self.stale = ticks(SENSOR["stale_ms"])
        self.quantum = SENSOR["quantum_N"]
        self.noise = noise
        self.rng = random.Random(seed)
        self.pending = deque()
        self.clock = 0
        self.stamp = -1
        self.value = 0.0
        self.peak = 0.0
        self.cut = None
        self.trip = None
        self.reading = None

    def advance(self, delta, force, drop=False):
        self.clock += delta
        if self.clock % self.period == 0 and not drop:
            x = force + self.rng.uniform(-self.noise, self.noise)
            self.pending.append(
                (self.clock, max(0, round(x / self.quantum) * self.quantum))
            )
        while self.pending and self.pending[0][0] + self.delay <= self.clock:
            self.stamp, self.value = self.pending.popleft()
            self.peak = max(self.peak, self.value)

    def fresh(self):
        return self.stamp >= 0 and self.clock - self.stamp <= self.stale

    def limit(self, cmd_z, k):
        if not self.fresh():
            raise ValueError("stale")
        if self.cut is None and self.peak > 3 and self.value < 0.70 * self.peak:
            self.trip = self.clock
            self.reading = self.stamp
            self.cut = cmd_z + self.peak / k
        return cmd_z if self.cut is None else max(self.cut, cmd_z)
