"""Deterministic local mechanics within the unchanged digital schedule."""

import mujoco as mj
import numpy as np
from ..v5.trial import RackTrial as Prior, position, require, Trial
from .cell import Cell


class WorkCell(Cell):
    """Within one seed, identical prefixes across scenes have identical autonomous local dynamics."""

    def run(self, op, fault="", frames=None):
        if self.cache is None:
            yield from super().run(op, fault, frames)
            return
        mask = mj.mjtState.mjSTATE_INTEGRATION
        buf = np.empty(mj.mj_stateSize(self.m, mask))
        mj.mj_getState(self.m, self.d, buf, mask)
        key = (
            self.variant,
            self.kind,
            str(self.params),
            self.mode,
            self.latched,
            self.visits,
            self.fit,
            self.hz,
            self.delay,
            tuple(self.loads),
            op,
            fault,
            buf.tobytes(),
            tuple(self.load),
            self.reaction,
        )
        if key in self.cache:
            (
                f,
                end,
                self.mode,
                self.latched,
                self.visits,
                self.load,
                self.reaction,
                self.packet,
                self.last,
            ) = self.cache[key]
            self.pending = self.packet
            # Advance the independent order clock by every archived 2 ms interval.
            frames.extend(f)
            for _ in range(len(f) - 1):
                yield True
            mj.mj_setState(self.m, self.d, end, mask)
        else:
            yield from super().run(op, fault, frames)
            mj.mj_getState(self.m, self.d, buf, mask)
            self.cache[key] = (
                np.asarray(frames, np.float32),
                buf,
                self.mode,
                self.latched,
                self.visits,
                self.load,
                self.reaction,
                self.packet,
                self.last,
            )


class RackTrial(Prior):
    cache = None

    def issue(self, kind, name, role, site):
        require(name not in self.cells, "duplicate")
        c = self.cells[name] = WorkCell(
            kind, position(self.seed, kind, name), self.variant
        )
        c.cache = self.cache
        yield from self.operate(site, name, "place")
        if kind == "ep15":
            yield from self.operate(site, name, "open")
        yield from Trial.issue(self, kind, name, role, site)
