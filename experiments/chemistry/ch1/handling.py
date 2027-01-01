"""Powder feeding and probe rinsing for CH1, simulated. Units: s, mg, mL, mmol.

All numbers are assumptions, not measurements. Policies use only public methods;
names starting with an underscore are hidden state.
"""
import math

from .baseline import Stop

BUFFER_ACID_MMOL_PER_ML = 0.025  # acid form in 0.05 mol/L phosphate buffer at pH 7
BUFFER_KA = 6.3e-8
RINSE_ML = 2.0


class Feeder:
    """Vibrating powder feeder over a balance that lags by about a second."""

    def __init__(self, rng, fault=None):
        self._rng, self._fault = rng, fault
        # library feeder.flow_mg_s: coarse 15, fine 2; unit-to-unit spread of 30% is assumed
        self._rate = {"coarse": 15 * rng.uniform(0.7, 1.3), "fine": 2 * rng.uniform(0.7, 1.3)}
        if fault == "feeder_slow":
            self._rate = {k: 0.3 * v for k, v in self._rate.items()}
        self._fall_s, self._lag = rng.uniform(0.2, 0.5), rng.uniform(0.5, 1.5)
        self._mass = self._shown = self._fed_s = self.time_s = 0.0

    def _advance(self, seconds):
        self.time_s += seconds
        self._shown += (self._mass - self._shown) * (1 - math.exp(-seconds / self._lag))

    def feed(self, seconds, mode="coarse"):
        """Vibrate for a while. Powder in flight still lands afterwards."""
        if not 0.05 <= seconds <= 20:
            raise ValueError("feed must be in [0.05, 20] s")
        flowing = seconds + self._fall_s + (4.0 if self._fault == "feeder_runaway" else 0.0)
        if self._fault == "feeder_empty":
            flowing = max(0.0, min(flowing, 6.0 - self._fed_s))
        self._fed_s += flowing
        landed = self._rate[mode] * flowing * max(0.3, self._rng.gauss(1, 0.2))
        if self._rng.random() < (0.15 if self._fault == "clumps" else 0.03) * seconds:
            landed += self._rng.uniform(2, 20 if self._fault == "clumps" else 10)  # a sieve holds larger clumps
        self._mass += max(0.0, landed)
        self._advance(seconds)

    def read(self):
        """Balance reading after a 4 s wait."""
        self._advance(4.0)
        return self._shown + self._rng.gauss(0, 0.3)


def feed_powder(feeder, target_mg, tolerance_mg, limit=60, fraction=0.5):
    """Coarse pulses to 30 mg short of the target, then fine ones. Learn mg/s from each pulse."""
    def settled():
        last = feeder.read()
        for _ in range(5):
            now = feeder.read()
            if abs(now - last) < 1.5:
                return now
            last = now
        raise Stop("scale_unstable")

    mass, trace, rates = settled(), [], {"coarse": 20.0, "fine": 3.0}  # pessimistic fast rates
    # stop a little inside the window so a second weighing still agrees
    low, high = target_mg - tolerance_mg + 3.0, target_mg + tolerance_mg - 1.5
    idle = 0
    while mass < low:
        if len(trace) >= limit:
            raise Stop("feed_limit")
        mode = "coarse" if target_mg - mass > 30 else "fine"
        rate = rates[mode]
        seconds = min(20.0, max(0.3, fraction * (target_mg - mass) / rate - 0.3))
        feeder.feed(seconds, mode)
        now = settled()
        trace.append((seconds, now))
        gained = now - mass
        idle = idle + 1 if gained < 0.3 else 0
        if idle >= 3:
            raise Stop("feeder_empty")
        if seconds >= 0.5 and gained > 1:
            rates[mode] = max(rate * 0.5, gained / (seconds + 0.3))
        mass = now
    if mass > high:
        raise Stop("solid_overshoot")
    return mass, trace


class Rinse:
    """Probe carrying a buffer film, dipped in fresh water each time."""

    def __init__(self, rng, fault=None):
        self._rng, self._fault = rng, fault
        self._film_ml = rng.uniform(0.05, 0.15)
        self._kept = rng.uniform(0.7, 0.9) if fault == "probe_fouled" else rng.uniform(0.05, 0.3)
        self.time_s = 0.0

    def dip(self):
        """One dip. Returns rinse-water conductivity relative to the buffer."""
        released = self._film_ml * (1 - self._kept)
        self._film_ml *= self._kept
        self.time_s += 6.0
        if self._fault == "dead_conductivity":
            return 0.0
        if self._fault == "dirty_rinse_water":
            released += 0.004
        return max(0.0, released / RINSE_ML * (1 + self._rng.gauss(0, 0.05)) + self._rng.gauss(0, 2e-5))

    def _carried_mmol(self):
        return self._film_ml * BUFFER_ACID_MMOL_PER_ML


def rinse_probe(station, clean=4e-4, limit=8):
    """Dip until the water is nearly clean and each dip removes most of the film."""
    trace = [station.dip()]
    if trace[0] < 3e-3:  # a wet probe always brings some buffer along
        raise Stop("conductivity_dead")
    while len(trace) < limit:
        trace.append(station.dip())
        if trace[-1] <= clean and trace[-1] <= 0.5 * trace[-2] + 1e-4:
            return trace
    raise Stop("probe_fouled")
