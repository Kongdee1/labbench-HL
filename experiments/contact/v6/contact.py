"""Empty tube, local YZ section. Length mm, load N, time s, internal angles rad."""

import json
from math import cos, sin, hypot, radians, degrees, exp
from pathlib import Path

HERE = Path(__file__).parent
DATA = json.loads((HERE / "parameters.json").read_text())
EST = DATA["drawing_estimates"]
CFG = DATA["assumptions"]
H = EST["hinge_radius"]
R = 2.0  # v5 solid nose, axis parallel to hinge
U = 8.7  # nominal radial offset from tube axis
K = CFG["contact_N_mm"]
BOTTOM = [(u, 1 - d) for u, d in EST["lower_section_radius_drop"]]
TOP = [(6.5, 1), (9.35, 1), (9.61, 0.80), (9.70, 0)]
FLAT = [(6.5, -1), (10, -1)]


def edges(profile):
    return [
        (x, z, u - x, v - z, (u - x) ** 2 + (v - z) ** 2)
        for (x, z), (u, v) in zip(profile, profile[1:])
    ]


FACES = {False: edges(BOTTOM), True: edges(TOP), "flat": edges(FLAT)}


def surface(u, z, face):
    """Distance to a finite polyline, closest point and normal toward the ear."""
    best = float("inf")
    for x, y, dx, dy, n in FACES[face]:
        t = min(1.0, max(0.0, ((u - x) * dx + (z - y) * dy) / n))
        a, b = x + t * dx, y + t * dy
        d2 = (a - u) ** 2 + (b - z) ** 2
        if d2 < best:
            best, px, pz = d2, a, b
    d = max(1.0e-10, best**0.5)
    return d, px, pz, (px - u) / d, (pz - z) / d


def tangent():
    low, high = -7.0, -3.0
    for _ in range(50):
        mid = (low + high) / 2
        if surface(U, mid, False)[0] > R:
            low = mid
        else:
            high = mid
    return low


OPEN_Z = tangent()


def rotate(u, z, angle):
    c, s = cos(angle), sin(angle)
    return (u + H) * c - z * s - H, (u + H) * s + z * c


def rect(u, z, half, lo, hi):
    return hypot(max(abs(u) - half, 0), max(0, lo - z, z - hi)) - R


def sample(tool, angle, closing=False, flat=False):
    x, y, h = tool
    u, z = rotate(y, h, -angle)
    d, a, b, nr, nz = surface(u, z, "flat" if flat and not closing else closing)
    width = EST["tab_width_assumed"] / 2
    overlap = min(x + 3, width) - max(x - 5, -width)
    depth = max(0.0, R - d) if overlap > 0 else 0.0
    lever = (a + H) * nz - b * nr
    # v5 keep-out envelopes, expressed relative to the cap midplane.
    guard = min(rect(y, h, 5.55, -2.8, -0.8), rect(u, z, 5.7, -3.15, -0.9))
    if not flat:
        guard = min(
            guard,
            rect(y, h, 6.98, -2, -1),
            rect(u, z, 6.5, -1, 1),
            rect(y, h, 5.4, -40, -1),
        )
    return depth * K, lever, guard, overlap, d - R


def relax(angle, rest, tau, seconds):
    """Overdamped free return after removal of load. No claim of measured dynamics."""
    return rest + (angle - rest) * exp(-seconds / tau)


class Cap:
    def __init__(self, release, rest_deg, tau):
        self.angle = 0.0
        self.latched = True
        self.rest = radians(rest_deg)
        self.tau = tau
        # Proxy normal load converted to a moment at the nominal contact point.
        self.threshold = release * sample((0, U, OPEN_Z), 0)[1]
        self.k = CFG["torsion_Nmm_rad"]

    def step(self, tool, dt):
        f, lever, guard, overlap, gap = sample(tool, self.angle)
        if self.latched and f * lever >= self.threshold:
            self.latched = False
        if not self.latched:
            # Linearized implicit Euler for a unilateral contact spring.
            # Free motion if the advancing cap outruns the pushing tool.
            c = self.k * self.tau
            moment = self.k * (self.rest - self.angle)
            da = dt * moment / (c + dt * self.k)
            if overlap > 0 and -gap - lever * da > 0 and lever > 0:
                da = (
                    dt
                    * (moment - K * gap * lever)
                    / (c + dt * (self.k + K * lever * lever))
                )
            self.angle = max(0.0, self.angle + da)
        return f, guard, overlap

    def free_angle(self, seconds):
        return (
            degrees(relax(self.angle, self.rest, self.tau, seconds))
            if not self.latched
            else 0.0
        )
