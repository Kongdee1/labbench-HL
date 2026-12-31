"""Dry rack, one flexure and a single cap DOF. mm, rad, N, s."""

from dataclasses import dataclass
from math import cos, sin, sqrt, radians, copysign
from pathlib import Path

from ..v6.contact import Cap, CFG, H, K, sample

HERE = Path(__file__).parent
RIM = 6.5
BEAD = 1.5
WIDTH = 7.0
THICK = 0.9
SPAN = 28.0
SLOT = 6.0
E_ASSUMED = 200_000.0  # N/mm², stiffness scenario only
RATE = E_ASSUMED * WIDTH * THICK**3 / (4 * SPAN**3)
DT = CFG["dt_s"]


@dataclass(frozen=True)
class Leaf:
    center_deg: float = 96.0
    bite: float = 0.60
    rate: float = RATE
    friction: float = 0.08

    @property
    def xyz(self):
        a = radians(self.center_deg)
        return RIM + BEAD - self.bite, H * (1 - cos(a)), H * sin(a)

    def deflection(self, a):
        # Project the sphere centre into the rotating lid frame. The rim
        # is a finite cylinder with axial half-thickness 1 mm.
        d = a - radians(self.center_deg)
        u = H * (cos(d) - 1)
        dz = max(0.0, abs(H * sin(d)) - 1.0)
        if dz >= BEAD:
            return 0.0
        required = (RIM + sqrt(BEAD**2 - dz**2)) ** 2 - u * u
        return max(0.0, sqrt(max(0.0, required)) - (RIM + BEAD - self.bite))

    def response(self, a):
        # Negative gradient of the spring energy, plus sliding resistance.
        dx = self.deflection(a)
        if not dx:
            return 0.0, 0.0
        eps = 1.0e-5
        slope = (self.deflection(a + eps) - self.deflection(a - eps)) / (2 * eps)
        force = self.rate * dx
        return -force * slope, self.friction * force * H


class RackCap(Cap):
    def __init__(self, release, rest_deg, tau, leaf):
        super().__init__(release, rest_deg, tau)
        self.leaf = leaf
        self.peak_dx = 0.0
        self.min_gap = float("inf")
        self.max_load = 0.0

    def step(self, tool, closing=False, seat=None, dt=DT):
        # Off to the side the cylinder cannot touch any target or guard.
        if tool[0] + 3 < -6.98:
            load, arm, guard, span, gap = 0.0, 0.0, -6.98 - tool[0] - 3, 0.0, 0.0
        else:
            load, arm, guard, span, gap = sample(tool, self.angle, closing)
        if self.leaf:
            guard = min(guard, self.leaf.xyz[0] - BEAD - (tool[0] + 3))
        self.min_gap = min(self.min_gap, guard)
        self.max_load = max(self.max_load, load)
        if self.latched:
            if closing or load * arm < self.threshold:
                return load, guard
            self.latched = False
        elif (
            closing
            and seat is not None
            and self.angle <= 1.0e-8
            and -load * arm >= seat * H
        ):
            self.latched = True
            self.angle = 0.0
            return load, guard
        # Implicit normal compliance, over-damped hinge; friction is a
        # reduced sliding moment, not an extra positional clamp.
        torque = self.k * (self.rest - self.angle)
        drag = 0.0
        if self.leaf and self.angle > radians(60):
            spring, drag = self.leaf.response(self.angle)
            torque += spring
            self.peak_dx = max(self.peak_dx, self.leaf.deflection(self.angle))

        def slip(m):
            return copysign(max(0.0, abs(m) - drag), m)

        visc = self.k * (self.tau + dt)
        da = dt * slip(torque) / visc
        if span > 0 and -gap - arm * da > 0 and (arm < 0 if closing else arm > 0):
            da = dt * slip(torque - K * gap * arm) / (visc + dt * K * arm * arm)
        self.angle = max(0.0, self.angle + da)
        return load, guard
