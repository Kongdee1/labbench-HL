"""Infrastructure-owned simulation. Policies receive detached observations only."""

from contextlib import AbstractContextManager

import mujoco as mj
import numpy as np

from .api import Action, Oracle, Pose, Sensors
from .scene import build
from .task import T01

SUBSTEPS = 10
# Per-axis motor target slew rate in m/s. The two jaws each move by half the gap.
SPEED = np.array([0.20, 0.20, 0.15, 0.05, 0.05])


def targets(action: Action) -> np.ndarray:
    return np.array(
        [action.x, action.y, action.z, action.gap / 2, action.gap / 2], dtype=float
    )


class Workcell(AbstractContextManager):
    def __init__(self, *, rgb: bool = True):
        self._rgb = rgb
        self._renderer = None
        self._data = None

    def reset(self, *, seed: int) -> Sensors:
        model = build(seed)
        self.close()
        self._model = model
        self._data = mj.MjData(model)
        return self.restart()

    def restart(self) -> Sensors:
        """Reuse the same compiled scene, including any attached viewer."""
        self._check_ready()
        mj.mj_resetData(self._model, self._data)
        self._data.ctrl[:] = targets(Action())
        mj.mj_forward(self._model, self._data)
        return self.observe()

    def _check_ready(self):
        if self._data is None:
            raise RuntimeError("Call reset(seed=...) before using the workcell")

    @property
    def period_s(self) -> float:
        self._check_ready()
        return self._model.opt.timestep * SUBSTEPS

    def step(self, action: Action) -> Sensors:
        self._check_ready()
        goal = targets(action)
        lo, hi = self._model.actuator_ctrlrange.T
        if not np.isfinite(goal).all() or (goal < lo).any() or (goal > hi).any():
            raise ValueError("Action outside motor travel or non-finite")
        delta = SPEED * self._model.opt.timestep
        for _ in range(SUBSTEPS):
            self._data.ctrl[:] += np.clip(goal - self._data.ctrl, -delta, delta)
            mj.mj_step(self._model, self._data)
            self._after_substep()
        # Refresh transforms, contacts and force feedback at the integrated time.
        mj.mj_forward(self._model, self._data)
        return self.observe()

    def _after_substep(self) -> None:
        """Trusted instrumentation hook for contacts at each physics step."""

    def render(self) -> np.ndarray:
        self._check_ready()
        if self._renderer is None:
            self._renderer = mj.Renderer(self._model, height=480, width=640)
        self._renderer.update_scene(self._data, camera="overview")
        return self._renderer.render().copy()

    def observe(self) -> Sensors:
        self._check_ready()
        d = self._data
        names = ("x", "y", "z", "left", "right")
        return Sensors(
            d.time,
            tuple(float(d.joint(n).qpos[0]) for n in names),
            tuple(map(float, d.actuator_force)),
            self.render() if self._rgb else None,
        )

    def oracle(self) -> Oracle:
        """For infrastructure diagnostics only. Never pass this to sensor policies."""
        sensors = self.observe()
        objects = {}
        for name, _ in T01.destinations:
            body = self._data.body(name)
            objects[name] = Pose(
                tuple(map(float, body.xpos)), tuple(map(float, body.xquat))
            )
        return Oracle(sensors, objects)

    def close(self):
        if self._renderer is not None:
            self._renderer.close()
            self._renderer = None
        self._data = None

    def __exit__(self, *exc):
        self.close()
