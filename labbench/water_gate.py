"""Sensor-only agreement policy for the synthetic T03 water fixture."""

from .gravimetry import Evidence, Task, review


def gate(task: Task, main: Evidence, reference: Evidence, limit_ug: int) -> str | None:
    """Return a veto reason. Neither channel can substitute for the other."""
    if type(limit_ug) is not int or limit_ug < 0:
        raise ValueError("Expected nonnegative integer micrograms")
    primary = review(task, main)
    secondary = review(task, reference)
    if "inspect" in (primary, secondary):
        return "inspect"
    if main.net_ug is None or reference.net_ug is None:
        return "no_reference"
    if "wait" in (primary, secondary):
        return "unstable"
    if abs(main.net_ug - reference.net_ug) > limit_ug or primary != secondary:
        return "conflict"
    return None
