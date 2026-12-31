"""Use one extra observation of the empty receiver before dispensing."""

from control import Controller
from panel import read
from vision import estimate


class ZeroCheck(Controller):
    samples = 0

    def step(self, panel, side):
        if self.samples < 2:
            value = read(panel)
            if value == "wait":
                return 0
            if value == "reject" or abs(value) > 500:
                self.veto = "zero"
                return "reject"
            if self.camera and (
                not side or len(side) != 69120 or estimate(side, self.water) != 0
            ):
                self.veto = "empty_image"
                return "reject"
            self.samples += 1
            if self.samples < 2:
                return 0
        return super().step(panel, side)
