"""Nominal standard DH, mm and radians. No calibration, dynamics or hardware control."""

import json
from math import acos, atan2, cos, hypot, pi, sin
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parents[2] / "library/assemblies/arm-v1.json"
CELL = json.loads(CONFIG.read_text())
ARM = CONFIG.parent / CELL["arm"]
SHARED = CONFIG.parent / CELL["shared"]
SPEC = json.loads(ARM.read_text())["spec"]
BENCH = json.loads(SHARED.read_text())
D = CELL["design"]
TOOL = BENCH["gripper"]
LENGTH = TOOL["length_mm"] + TOOL["size_mm"][2] + D["adapter_mm"]
DH = SPEC["standard_dh"]
LINKS = list(zip(DH["a_mm"], DH["d_mm"], np.radians(DH["alpha_deg"]), strict=True))
DOWN = np.diag([1.0, -1.0, -1.0])
SIDE = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]])
UP = np.array([0.0, 0.0, 1.0])


def forward(q):
    """Return base, six joint-frame origins, fingertip midpoint and final orientation."""
    points = [np.zeros(3)]
    R = np.eye(3)
    for theta, (a, d, alpha) in zip(q, LINKS, strict=True):
        c, s = cos(theta), sin(theta)
        u, v = cos(alpha), sin(alpha)
        points.append(points[-1] + R @ [a * c, a * s, d])
        R = R @ [[c, -s * u, s * v], [s, c * u, -c * v], [0, v, u]]
    points.append(points[-1] + LENGTH * R[:, 2])
    return np.array(points), R


def inverse(tip, R):
    """Enumerate shoulder, wrist and elbow branches for this arm family."""
    tip = np.asarray(tip, dtype=float)
    if (
        tip.shape != (3,)
        or not np.isfinite(tip).all()
        or R.shape != (3, 3)
        or not np.allclose(R.T @ R, np.eye(3))
        or not np.isclose(np.linalg.det(R), 1)
    ):
        raise ValueError("invalid target")
    d1, _, _, d4, d5, d6 = DH["d_mm"]
    a, b = DH["a_mm"][1:3]
    z = R[:, 2]
    w = tip - (LENGTH + d6) * z
    rho = hypot(*w[:2])
    if rho < d4:
        return
    centre = atan2(w[1], w[0]) + pi / 2
    eps = sin(np.radians(D["singularity_margin_deg"]))
    for sign in (-1, 1):
        q1 = centre + sign * acos(d4 / rho)
        radial = np.array([cos(q1), sin(q1), 0])
        normal = np.cross(radial, UP)
        if abs(w @ radial) < D["min_shoulder_radius_mm"]:
            continue
        for wrist in (-1, 1):
            q5 = wrist * acos(np.clip(z @ normal, -1, 1))
            if abs(sin(q5)) < eps:
                continue
            x4 = (cos(q5) * normal - z) / sin(q5)
            z4 = np.cross(x4, normal)
            phi = atan2(x4[2], x4 @ radial)
            x5 = cos(q5) * x4 + sin(q5) * normal
            q6 = atan2(-R[:, 0] @ z4, R[:, 0] @ x5)
            elbow = w - d5 * z4 - d4 * normal - d1 * UP
            x, y = elbow @ radial, elbow[2]
            c3 = (x * x + y * y - a * a - b * b) / (2 * a * b)
            if abs(c3) > 1:
                continue
            for fold in (-1, 1):
                q3 = fold * acos(c3)
                if abs(sin(q3)) < eps:
                    continue
                q2 = atan2(y, x) - atan2(b * sin(q3), a + b * c3)
                q = np.array([q1, q2, q3, phi - q2 - q3, q5, q6])
                q = (q + pi) % (2 * pi) - pi
                points, actual = forward(q)
                if (
                    np.linalg.norm(points[-1] - tip) > 1e-6
                    or np.linalg.norm(actual - R) > 1e-8
                ):
                    raise ArithmeticError("forward check failed")
                if min(points[1:-1, 2]) >= 0:
                    yield q
