"""Independent drive diagnostics. Leave the predeclared contact checks unchanged."""

import numpy as np

from model import ARM


def velocity_peaks(pose, dt):
    # implicitfast integrates hinge and slide coordinates with the post-step
    # joint velocities. Backward differences recover them before trace rounding.
    rate = np.diff(pose[:, :4], axis=0) / dt
    a = rate[:, 0] * ARM["L1"]
    b = (rate[:, 0] + rate[:, 1]) * ARM["L2"]
    tip = np.sqrt(a**2 + b**2 + 2 * a * b * np.cos(pose[1:, 1]))
    return {
        "angularRadS": np.max(np.abs(rate[:, :3]), axis=0).tolist(),
        "verticalMMs": float(np.max(np.abs(rate[:, 3])) * 1000),
        "horizontalMMs": float(tip.max()),
    }
