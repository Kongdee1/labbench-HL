"""Retain v2's public digital job and MO4 clock. Only change the dry local fixture."""

from ..v1.trial import Trial
from ..v1.ledger import require
from ..v2.trial import ContactTrial
from .cell import Cell, fixture
from .model import SPEC


def position(seed, kind, name):
    # Distinct slots on a full rack. Each challenge replaces all other occupants.
    rack = SPEC["rack"][kind]
    idx = int(name.removeprefix("EP" if kind == "ep15" else "P")) - 1
    row, col = divmod(
        (idx * 5 + seed) % (rack["rows"] * rack["columns"]), rack["columns"]
    )
    params = fixture(seed, kind, name)
    params["slot"] = (row, col)
    return params


class RackTrial(ContactTrial):
    def issue(self, kind, name, role, site):
        require(name not in self.cells, "duplicate")
        self.cells[name] = Cell(kind, position(self.seed, kind, name))
        yield from self.operate(site, name, "place")
        if kind == "ep15":
            yield from self.operate(site, name, "open")
        yield from Trial.issue(self, kind, name, role, site)

    def activity(self, event, station, steps=150, **data):
        if event in ("pack", "sealed_rack", "lock", "post_store"):
            require(
                all(c.mode in ("closed", "returned") for c in self.cells.values()),
                "unconfirmed",
            )
            if event == "post_store":
                require(
                    all(c.mode == "returned" for c in self.cells.values()), "unreturned"
                )
            yield from Trial.activity(self, event, station, steps, **data)
            return
        yield from super().activity(event, station, steps, **data)
        if event == "recap":
            name = data["vessel"]
            if self.cells[name].visits == 2:
                yield from self.operate(station, name, "return")
