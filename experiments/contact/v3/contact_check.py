"""Compare the cylinder/box distance to their projected overlap on the jaw axis."""

import json
from unittest.mock import patch
import mujoco as mj
import numpy as np
from .bench import trial


def inspect(dt):
    step = mj.mj_step
    worst = {}

    def check(m, d):
        step(m, d)
        barrel = m.geom("barrel").id
        right = m.geom("right_pad").id
        for i in np.flatnonzero(d.contact.dist < -worst.get("solver_mm", 0) / 1000):
            c = d.contact[i]
            if set(c.geom) != {barrel, right}:
                continue
            # Rigid support along world X for an arbitrarily tilted cylinder.
            r, h, _ = m.geom_size[barrel]
            a = d.geom_xmat[barrel, 2]
            xmax = d.geom_xpos[barrel, 0] + r * np.sqrt(max(0, 1 - a * a)) + h * abs(a)
            xmin = d.geom_xpos[right, 0] - m.geom_size[right, 0]
            worst.update(
                solver_mm=float(-1000 * c.dist),
                projected_x_mm=float((xmax - xmin) * 1000),
                normal=c.frame[:3].tolist(),
                time_s=float(d.time - dt),
            )

    with patch.object(mj, "mj_step", check):
        row = trial("ep15", 1947679826, dt)
    return dict(
        seed=row["seed"],
        step_ms=dt * 1000,
        phase_metrics=row["phases"],
        worst_right_pad=worst,
    )


if __name__ == "__main__":
    print(json.dumps([inspect(dt) for dt in (0.001, 0.0005, 0.00025)], indent=2))
