"""Simulation-only positional commands. Inputs are noisy load and camera angle."""

from math import radians

LOAD_STOP = 30.0
START = -1.30
STEP = 0.012
BUDGET = 2.4
TARGET = 0.9


def probe(read, feedback):
    # Input is signed travel along the nominal normal. No actual offset is supplied.
    if not feedback:
        return 0.0, read(0.0), 1
    step = START
    for i in range(1, 205):
        load = read(step)
        if load >= LOAD_STOP:
            return step, load, i
        if load >= TARGET or step >= START + BUDGET:
            return step, load, i
        step = min(step + STEP, START + BUDGET)
    raise RuntimeError("unreachable probe budget")


def advance(phase, load, observed_deg, feedback):
    if load >= LOAD_STOP:
        return phase, "load_stop"
    if feedback and observed_deg >= 110:
        return phase, "observed"
    if phase >= radians(115 if feedback else 110):
        return phase, "travel_end"
    # Advance more slowly while the hook remains loaded.
    step_deg = 0.05 if feedback and load > 2 else 0.18
    return min(phase + radians(step_deg), radians(115 if feedback else 110)), None


class Follow:
    """Push vertically until observed release, then avoid chasing a springing lid."""

    def __init__(self, radial_reading=None):
        self.rise = START
        # Optional camera measurement of nose centre relative to the visible tube axis.
        # Begin closer to the bottom of the hook, then clear the flange.
        self.correction = 0.0 if radial_reading is None else 8.70 - radial_reading
        self.outward = 0.0 if radial_reading is None else -0.32
        self.clear_at = 0.60
        self.phase = 0.0
        self.released = False
        self.touch = None

    def update(self, load, observed_deg):
        if load >= LOAD_STOP:
            return "load_stop"
        if not self.released:
            if self.touch is None and load >= TARGET:
                self.touch = self.rise
            if observed_deg > 0.4:
                self.released = True
            elif self.rise >= 1.65 or (
                self.touch is None and self.rise >= START + BUDGET
            ):
                return "travel_end"
            else:
                self.rise += STEP if self.touch is None else 0.006
                return None
        # Relax preload and move away from the tube before advancing.
        if abs(self.rise) > 0.001 or self.outward < self.clear_at:
            self.outward = min(self.clear_at, self.outward + 0.035)
            self.rise -= min(0.035, max(-0.035, self.rise))
            return None
        self.phase, reason = advance(self.phase, load, observed_deg, True)
        return reason
