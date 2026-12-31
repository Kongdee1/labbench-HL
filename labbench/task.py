"""Task metadata. Scoring needs a trusted trace richer than a debug Oracle."""

from dataclasses import dataclass
from typing import Protocol, TypeVar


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


Frame = TypeVar("Frame", contravariant=True)


class Evaluator(Protocol[Frame]):
    def evaluate(self, task: Task, trajectory: tuple[Frame, ...]) -> Evaluation: ...
