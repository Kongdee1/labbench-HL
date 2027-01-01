"""Reuse the v3 digital schedule and the same tube identities."""

from ..v3.trial import RackTrial as Base, position
from ..v1.ledger import require
from ..v1.trial import Trial
from .cell import Cell


class RackTrial(Base):
    def __init__(self, seed, scene, variant, record=False):
        super().__init__(seed, scene, record)
        self.variant = variant

    def issue(self, kind, name, role, site):
        require(name not in self.cells, "duplicate")
        self.cells[name] = Cell(kind, position(self.seed, kind, name), self.variant)
        yield from self.operate(site, name, "place")
        if kind == "ep15":
            yield from self.operate(site, name, "open")
        yield from Trial.issue(self, kind, name, role, site)
