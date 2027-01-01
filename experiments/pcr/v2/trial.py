"""Couple the fixed v1 dry job to locally solved empty sockets on its 2 ms clock."""

import numpy as np
from ..v1.trial import Trial
from ..v1.ledger import Hold, require
from .cell import Cell, perturb


class ContactTrial(Trial):
    def __init__(self, seed, scene, record=False):
        super().__init__(seed, scene, record)
        self.cells = {}
        self.ops = []
        self.tracks = []

    def operate(self, site, name, op, fault=""):
        cell = self.cells[name]
        i = len(self.ops)
        t = self.w.t
        self.w.tick("contact_start", station=site, vessel=name, op=op, index=i)
        frames = []
        yield from cell.run(op, fault, frames)
        reading = cell.last
        if self.w.t - t != reading["steps"]:
            raise ValueError("coupling clock")
        self.tracks.append(np.array(frames, dtype=np.float32))
        self.ops.append(dict(index=i, t=t, station=site, vessel=name, **reading))
        self.w.tick(
            "contact_end",
            station=site,
            vessel=name,
            op=op,
            index=i,
            reason=reading["reason"],
        )
        if reading["reason"] != "ok":
            # No assertion of a seal without physical confirmation.
            if op == "close":
                self.ledger.sealed.discard(name)
            raise Hold("seal" if op == "close" else "contact_" + reading["reason"])

    def issue(self, kind, name, role, site):
        require(name not in self.cells, "duplicate")
        self.cells[name] = Cell(kind, perturb(self.seed, name))
        yield from self.operate(site, name, "place")
        if kind == "ep15":
            yield from self.operate(site, name, "open")
        yield from super().issue(kind, name, role, site)

    def activity(self, event, station, steps=150, **data):
        name = data.get("vessel")
        if event == "setup":
            # v1 removes the four logical seals together after this activity.
            for p in self.ledger.tubes.values():
                yield from self.operate(station, p, "open")
        elif event == "uncap" and name in self.cells:
            yield from self.operate(station, name, "open")
        elif event == "recap":
            # The original ledger tentatively adds the seal before issuing the command.
            self.ledger.sealed.discard(name)
            yield from self.operate(station, name, "close")
            self.ledger.sealed.add(name)
        elif event == "seal":
            # The original fault input moves a physical shim. Only contact can stop or confirm.
            yield from self.operate(
                station, name, "close", "" if data["locked"] else "shim"
            )
            data["locked"] = self.cells[name].mode == "closed"
        elif event in ("pack", "sealed_rack", "lock", "post_store"):
            require(all(c.mode == "closed" for c in self.cells.values()), "unconfirmed")
        yield from super().activity(event, station, steps, **data)

    def dispense(self, src, dst, ul, site):
        for key in (src, dst):
            if key in self.cells:
                require(self.cells[key].mode == "open", "unconfirmed")
        yield from super().dispense(src, dst, ul, site)

    def play(self):
        r = super().play()
        r.update(
            operations=self.ops,
            fixtures={name: cell.params for name, cell in self.cells.items()},
        )
        return r
