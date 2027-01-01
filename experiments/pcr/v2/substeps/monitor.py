"""Read-only contact-pair latch in isolated, single-threaded simulation workers."""

import mujoco as mj
from ..model import SUB
from ..cell import Cell, perturb
from ..trial import ContactTrial, Trial, require


class MonitoredCell(Cell):
    """Keep the first transient collision even when separation precedes the 2 ms read."""

    def __init__(self, kind, params):
        super().__init__(kind, params)
        self.first = None
        self.samples = 0

    def capture(self, m, d):
        # MuJoCo invokes this after collision detection, before constraint forces.
        # No commands, positions, forces or solver settings are written here.
        if d is not self.d:
            return
        self.samples += 1
        if self.first is not None:
            return
        for pair in d.contact.geom.tolist():
            if tuple(pair) not in self.pairs:
                self.first = dict(
                    tick=(self.samples - 1) // SUB + 1,
                    substep=(self.samples - 1) % SUB + 1,
                    pair="/".join(m.geom(i).name for i in pair),
                )
                break

    def observe(self):
        load, bad = super().observe()
        return load, self.first["pair"] if self.first else bad

    def run(self, op, fault="", frames=None):
        self.first = None
        self.samples = 0
        it = super().run(op, fault, frames)
        callback = self.capture
        # The callback slot is process-wide. Refuse a busy slot, release it before
        # every yield, including exceptions and early termination of the generator.
        if mj.get_mjcb_control() is not None:
            raise RuntimeError("busy simulation callback")
        while True:
            mj.set_mjcb_control(callback)
            try:
                result = next(it, None)
            finally:
                mj.set_mjcb_control(None)
            if result is None:
                break
            yield result
        if self.samples != SUB * self.last["steps"]:
            raise ValueError("substep count")
        if self.first:
            self.last["first_contact"] = self.first


class MonitoredTrial(ContactTrial):
    def issue(self, kind, name, role, site):
        require(name not in self.cells, "duplicate")
        self.cells[name] = MonitoredCell(kind, perturb(self.seed, name))
        yield from self.operate(site, name, "place")
        if kind == "ep15":
            yield from self.operate(site, name, "open")
        yield from Trial.issue(self, kind, name, role, site)
