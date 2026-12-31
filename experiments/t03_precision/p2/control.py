from panel import read
from vision import estimate


class Controller:
    def __init__(self, goal, reversible, reserve, *, camera=True):
        self.camera = camera
        self.goal = goal
        self.water = reversible
        self.reserve = reserve
        self.n = self.moved = self.last = self.previous = 0
        self.gain = None
        self.removed = False
        self.optical = self.gap = None
        self.veto = None

    def step(self, panel, side):
        seen = read(panel)
        self.optical = self.gap = None
        if seen == "wait":
            return 0
        if seen == "reject":
            self.veto = "panel"
            return "reject"
        if self.camera:
            if side is not None and len(side) == 96 * 240 * 3:
                self.optical = estimate(side, self.water)
            if self.optical is None:
                self.veto = "image"
                return "reject"
            self.gap = seen - self.optical
            if abs(self.gap) > (14000 if self.water else 45000):
                self.veto = "conflict"
                return "reject"

        remaining = self.goal - seen
        tol = self.goal // 500
        bound = tol - self.reserve
        if abs(remaining) <= bound and (
            remaining <= 500 or self.n >= 7 or self.removed
        ):
            return "accept"
        if remaining < 0:
            if not self.water or self.removed:
                return "reject"
            self.removed = True
            self.last = 0
            return remaining

        change = seen - self.previous
        if self.last > 1500 and change > self.last * 0.3:
            self.moved += 1
            new = max(0.36, min(1.9, change / self.last))
            if self.gain and abs(new / self.gain - 1) < 0.10:
                new = 0.55 * self.gain + 0.45 * new
            self.gain = new

        if self.gain is None:
            amount = remaining * 0.71
        elif self.water:
            amount = (
                remaining * (0.79 if remaining > self.goal * 0.06 else 0.94) / self.gain
            )
        else:
            # Leave headroom for a clump instead of filling the whole gap.
            fraction = (
                0.68 if self.moved < 4 and remaining > self.goal * 0.006 else 0.89
            )
            if self.moved < self.n or self.n >= 6:
                fraction = 0.87
            amount = (
                min(fraction * remaining, max(0.45 * remaining, remaining - 350))
                / self.gain
            )
        self.n += 1
        self.previous = seen
        self.last = max(1, round(amount))
        return self.last
