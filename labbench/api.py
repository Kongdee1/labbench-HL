"""Public contracts. Positions and gaps in metres, forces in newtons."""

from dataclasses import dataclass
from typing import Protocol, TypeVar

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True)
class Action:
    """Absolute fingertip centre target and full jaw opening."""

    x: float = 0.0
    y: float = 0.0
    z: float = 0.100
    gap: float = 0.070


@dataclass(frozen=True, slots=True)
class Sensors:
    time_s: float
    # X, Y, Z, left and right outward displacements, in this order.
    joints_m: tuple[float, ...]
    forces_n: tuple[float, ...]
    rgb: NDArray[np.uint8] | None


@dataclass(frozen=True, slots=True)
class Pose:
    xyz_m: tuple[float, float, float]
    quat_wxyz: tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class Oracle:
    sensors: Sensors
    objects: dict[str, Pose]


Observation = TypeVar("Observation", Sensors, Oracle, covariant=True)


class Environment(Protocol[Observation]):
    def reset(self, *, seed: int) -> Observation: ...
    def step(self, action: Action) -> Observation: ...
    def close(self) -> None: ...


class Policy(Protocol):
    def __call__(self, observation: Sensors) -> Action: ...
