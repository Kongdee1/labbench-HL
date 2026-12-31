"""T03 concept model: offline replay of idealized, non-biological mass transfers.

All amounts are integer micrograms. This audit model consumes synthetic events,
not hardware commands. Its internal inventory is unavailable to a policy.
"""

from dataclasses import dataclass, replace
from enum import Enum


class Receiver(Enum):
    BEAKER = "beaker"
    FLASK = "volumetric_flask"
    PIPETTE = "supported_liquid_pipette"


class Material(Enum):
    LIQUID = "liquid"
    GRANULES = "granules"


class Location(Enum):
    SOURCE = "source"
    TOOL = "tool"
    TRANSIT = "in_flight"
    INSIDE = "inside_target"
    OUTSIDE = "on_target_exterior"
    OTHER = "wrong_receiver"
    LOST = "off_scale"


EDGES = {
    Location.SOURCE: {Location.TOOL},
    Location.TOOL: {Location.TRANSIT, Location.LOST},
    Location.TRANSIT: {
        Location.INSIDE,
        Location.OUTSIDE,
        Location.OTHER,
        Location.LOST,
    },
}


@dataclass(frozen=True)
class Task:
    material: Material
    receiver: Receiver
    target_id: str
    target_ug: int
    tolerance_ug: int
    # Effective remaining capacity for this material, supplied by fixture.
    capacity_ug: int

    def __post_init__(self):
        if not isinstance(self.receiver, Receiver) or not isinstance(
            self.material, Material
        ):
            raise ValueError("Unknown receiver or material")
        if self.receiver is Receiver.PIPETTE and self.material is not Material.LIQUID:
            raise ValueError("Unsupported receiver for granules")
        amounts = self.target_ug, self.tolerance_ug, self.capacity_ug
        if not self.target_id or any(type(x) is not int for x in amounts):
            raise ValueError("Expected target ID and integer micrograms")
        if not 0 <= self.tolerance_ug < self.target_ug <= self.capacity_ug:
            raise ValueError("Infeasible target")


@dataclass(frozen=True)
class Evidence:
    """Public, tared balance reading and externally observed checks, not truth."""

    observed_id: str | None
    net_ug: int | None
    stable: bool
    clear_of_tool: bool
    clean_exterior: bool | None


def review(task: Task, observation: Evidence) -> str:
    """Illustrative decision table only. 'candidate' is not a benchmark pass."""
    if (
        observation.observed_id != task.target_id
        or observation.clean_exterior is not True
    ):
        return "inspect"
    if (
        not observation.stable
        or not observation.clear_of_tool
        or observation.net_ug is None
    ):
        return "wait"
    if type(observation.net_ug) is not int or observation.net_ug < 0:
        return "inspect"
    error = observation.net_ug - task.target_ug
    if error > task.tolerance_ug or observation.net_ug > task.capacity_ug:
        return "over"
    return "under" if error < -task.tolerance_ug else "candidate"


@dataclass(frozen=True)
class Inventory:
    """Trusted mass ledger. Exterior residue still loads the receiving balance."""

    source: int
    tool: int = 0
    in_flight: int = 0
    inside_target: int = 0
    on_target_exterior: int = 0
    wrong_receiver: int = 0
    off_scale: int = 0

    def __post_init__(self):
        if any(type(m) is not int or m < 0 for m in vars(self).values()):
            raise ValueError("Mass must be nonnegative integer micrograms")

    def move(self, start: Location, end: Location, ug: int) -> "Inventory":
        if end not in EDGES.get(start, set()) or type(ug) is not int or ug <= 0:
            raise ValueError("Invalid transfer")
        new = replace(
            self,
            **{
                start.value: getattr(self, start.value) - ug,
                end.value: getattr(self, end.value) + ug,
            },
        )
        if sum(vars(new).values()) != sum(vars(self).values()):
            raise ArithmeticError("Unbalanced ledger")
        return new

    @property
    def pan_gain_ug(self) -> int:
        return self.inside_target + self.on_target_exterior

    def audit(self, task: Task, actual_id: str, evidence: Evidence) -> tuple[str, ...]:
        """Independent synthetic truth checks. No real-world certification."""
        failures = []
        if actual_id != task.target_id or self.wrong_receiver:
            failures.append("wrong_destination")
        if self.on_target_exterior or self.off_scale:
            failures.append("misdelivery")
        if self.in_flight:
            failures.append("unsettled")
        if self.inside_target > task.capacity_ug:
            failures.append("capacity")
        if abs(self.inside_target - task.target_ug) > task.tolerance_ug:
            failures.append("mass_error")
        if review(task, evidence) != "candidate":
            failures.append("unconfirmed")
        return tuple(failures)
