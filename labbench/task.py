"""Trusted task metadata and evaluation boundary. M1 has no official scorer."""

from dataclasses import dataclass
from typing import Protocol

from .api import Oracle


@dataclass(frozen=True, slots=True)
class Task:
    name: str
    # Object name and centre of the corresponding rack floor in world metres.
    destinations: tuple[tuple[str, tuple[float, float, float]], ...]


T01 = Task("T01", (("vial", (0.17, -0.075, 0.006)), ("block", (0.17, 0.075, 0.006))))


@dataclass(frozen=True, slots=True)
class Evaluation:
    success: bool
    position_error_m: dict[str, float]
    violations: tuple[str, ...]


class Evaluator(Protocol):
    def evaluate(self, task: Task, trajectory: tuple[Oracle, ...]) -> Evaluation: ...
