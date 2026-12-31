"""Privileged measurement adapter. No scoring and no policy callbacks."""

import numpy as np

from labbench.api import Pose
from labbench.sim import Workcell
from labbench.task import T01

from .t01 import PERIOD_S, TOOL, Frame, Sample


class RecordedCell(Workcell):
    def restart(self):
        observation = super().restart()
        if self.period_s != PERIOD_S:
            raise ValueError("Clock incompatible with T01 trace version")
        model = self._model
        self._labels = [
            model.geom(i).name or model.body(model.geom_bodyid[i]).name
            for i in range(model.ngeom)
        ]
        self._impacts = set()
        return observation

    def _after_substep(self):
        # mj_step's contact list describes the start of the integrated substep.
        for c in self._data.contact:
            a, b = (self._labels[i] for i in c.geom)
            if b in TOOL:
                a, b = b, a
            if a in TOOL and (b == "table" or b.endswith(("_slot", "_floor"))):
                self._impacts.add(f"collision:{a}:{b}")

    def frame(self) -> Frame:
        """Call once after reset and once after each step (after mj_forward)."""
        self._after_substep()
        contacts = {name: set() for name, _ in T01.destinations}
        for c in self._data.contact:
            a, b = (self._labels[i] for i in c.geom)
            for name in contacts:
                if a == name + "_shell":
                    contacts[name].add(b)
                if b == name + "_shell":
                    contacts[name].add(a)
        samples = {}
        for name, touching in contacts.items():
            body = self._data.body(name)
            sizes = self._model.geom(name + "_shell").size
            velocity = self._data.joint(name + "_free").qvel
            samples[name] = Sample(
                Pose(tuple(map(float, body.xpos)), tuple(map(float, body.xquat))),
                float(sizes[0]),
                float(sizes[1 if name == "vial" else 2]),
                float(np.linalg.norm(velocity[:3])),
                float(np.linalg.norm(velocity[3:])),
                tuple(sorted(touching)),
            )
        result = Frame(self._data.time, samples, tuple(sorted(self._impacts)))
        self._impacts.clear()
        return result
