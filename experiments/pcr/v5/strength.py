"""Diagnostic only: section loads from dry contact wrenches in the moving nose frame."""

from math import hypot, pi
import numpy as np
import mujoco as mj
from .model import ELASTIC, MAT, radius, Fit


def margins(mpa):
    # Fully reversed equivalent amplitude bounded by peak stress in the block.
    # No extension of the two published coupon points into a life prediction.
    sy = MAT["yield_MPa"]
    endurance = MAT["surface_factor"] * MAT["fatigue_1e7_MPa"]
    long = MAT["surface_factor"] * MAT["fatigue_1e8_MPa"]
    return dict(
        yield_factor=round(sy / mpa, 5) if mpa else None,
        fatigue_factor=round(endurance / mpa, 5) if mpa else None,
        fatigue_1e8=round(long / mpa, 5) if mpa else None,
        strength_ok=mpa * MAT["min_yield"] <= sy,
        fatigue_ok=mpa * MAT["min_fatigue"] <= endurance,
    )


def equivalent(axial, shear, bending, torque, area, section, torsion, shape):
    # Upper bound: combine maxima as if they were at the same point.
    sigma = abs(axial) / area + bending / section
    tau = abs(torque) / torsion + shape * shear / area
    return MAT["stress_factor"] * hypot(sigma, 3**0.5 * tau)


class Gauge:
    def __init__(self, m, variant, fit=Fit()):
        self.tip = m.geom("beak").id
        self.body = m.body("flex").id
        self.r = radius(variant, fit)
        self.back = variant == "back"
        self.buf = np.empty(6)
        self.peak = self.signed = self.now = self.high = self.low = 0.0
        self.site = ""
        self.peak_tick = None
        self.local = [0.0] * 6

    def step(self, m, d, clock):
        wrench = np.zeros(6)
        orientation = d.xmat[self.body].reshape(3, 3)
        origin = d.xpos[self.body]
        for i, contact in enumerate(d.contact):
            a, b = contact.geom
            if self.tip != a and self.tip != b:
                continue
            mj.mj_contactForce(m, d, i, self.buf)
            R = orientation.T @ contact.frame.reshape(3, 3).T
            force = R @ self.buf[:3] * (1 if self.tip == b else -1)
            offset = (orientation.T @ (contact.pos - origin)) * 1000
            wrench[:3] += force
            wrench[3:] += np.cross(offset, force) + 1000 * (R @ self.buf[3:]) * (
                1 if self.tip == b else -1
            )
        x, y, z, tx, ty, tz = wrench
        r = self.r
        a = ELASTIC["back_end"] - ELASTIC["root"] if self.back else 0.0
        by, bz = ty + a * z, tz - a * y
        self.signed = MAT["stress_factor"] * 4 * by / (pi * r**3)
        self.high = max(self.signed, self.high)
        self.low = min(self.signed, self.low)
        self.now = equivalent(
            x,
            hypot(y, z),
            hypot(by, bz),
            tx,
            pi * r * r,
            pi * r**3 / 4,
            pi * r**3 / 2,
            4 / 3,
        )
        name = "transition" if self.back else "root"
        if self.back:
            # Also screen the raised square section at its own centroid.
            w = ELASTIC["back_width"]
            h = ELASTIC["back_up"]
            base = equivalent(
                x,
                hypot(y, z),
                abs(ty - h * x) + abs(tz),
                tx + h * y,
                w * w,
                w**3 / 6,
                0.208 * w**3,
                1.5,
            )
            if base > self.now:
                self.now = base
                name = "rib"
        if self.now > self.peak:
            self.peak = self.now
            self.site = name
            self.local = wrench.tolist()
            self.peak_tick = clock

    def result(self):
        pk = float(self.peak)
        return dict(
            stress_MPa=pk,
            bend_min_MPa=float(self.low),
            bend_max_MPa=float(self.high),
            section=self.site,
            peak_tick=self.peak_tick,
            wrench=self.local,
            **margins(pk),
        )
