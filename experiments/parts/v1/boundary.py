"""The one-way boundary, checked by exhausting its states rather than by simulating motion.

Contamination control here is meant to be physical, not procedural: once something has been on
the post-amplification side it must not be able to come back. That claim is about what the
interlock allows, so it is checked by walking every reachable state of the port and the chute
and seeing whether a forbidden one exists. Geometry is checked separately, against the library:
the chute's throat has to pass a carrier, and the port's bore has to pass the needle.
"""

from dataclasses import dataclass
from itertools import product

from .spec import Spec

ZONES = ("pre", "lock", "post", "waste")


@dataclass(frozen=True)
class State:
    item: str  # where the item is
    outer: bool  # outer door open
    inner: bool  # inner door open
    touched_post: bool  # the item has been on the post-amplification side


def moves(state, faults=()):
    """Every move the hardware permits from here. The interlock is in the guards, not in a rule.

    A fault makes a guard read the wrong thing, which is how an interlock fails in practice:
    "outer_sensor_stuck_closed" means the interlock believes the outer door is shut when it is
    open, and "lock_forgets_history" means the lock cannot tell a used item from a fresh one.
    """
    out = []
    blind = "outer_sensor_stuck_closed" in faults
    amnesia = "lock_forgets_history" in faults
    if blind and not state.inner:
        out.append(State(state.item, state.outer, True, state.touched_post))
    if amnesia and state.inner and not state.outer and state.item == "post":
        out.append(State("lock", False, True, state.touched_post))
    if not state.inner and not state.outer:
        out.append(State(state.item, True, False, state.touched_post))
        out.append(State(state.item, False, True, state.touched_post))
    if state.outer and not state.inner:
        out.append(State(state.item, False, False, state.touched_post))
        if state.item == "pre":
            out.append(State("lock", True, False, state.touched_post))
        elif state.item == "lock" and not state.touched_post:
            out.append(State("pre", True, False, state.touched_post))
    if state.inner and not state.outer:
        out.append(State(state.item, False, False, state.touched_post))
        if state.item == "lock":
            out.append(State("post", False, True, True))
        elif state.item == "post":
            # Coming back through the inner door is what the lock is for: only an item that has
            # never been on the post side may do it, and nothing on the post side qualifies.
            if not state.touched_post:
                out.append(State("lock", False, True, state.touched_post))
    if state.item == "post":
        out.append(State("waste", state.outer, state.inner, True))  # the chute, one way only
    return out


def reachable(start=None, faults=()):
    start = start or State("pre", False, False, False)
    seen, queue = {start}, [start]
    while queue:
        for nxt in moves(queue.pop(), faults):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def violations(states=None):
    """States that would break the boundary: both doors open, or a used item back on the pre side."""
    states = states or reachable()
    both = [s for s in states if s.outer and s.inner]
    back = [s for s in states if s.touched_post and s.item in ("pre", "lock")]
    out_of_waste = [s for s in states if s.item == "waste" and not s.touched_post]
    return {"both_doors_open": both, "returned_after_post": back, "left_the_chute": out_of_waste}


def geometry(spec=None):
    """The boundary also has to physically pass what it is meant to pass, and no more."""
    spec = spec or Spec()
    carrier = spec.part("carrier-a")["spec"]["footprint"]
    throat = spec.get("chute.throat_mm")
    slot = spec.get("chute.slot_height_mm")
    bore = float(spec.part("supply-port")["spec"]["bore"])
    needle = spec.get("needle.od_mm")
    return {
        "chute_throat_mm": throat,
        "chute_slot_height_mm": slot,
        "plate_short_side_mm": min(carrier),
        "chute_passes_a_sealed_plate": throat >= min(carrier) and slot >= spec.get("plate.height_mm"),
        "chute_blocks_a_loaded_carrier": slot < spec.get("carrier.loaded_height_mm"),
        "port_bore_mm": bore,
        "needle_od_mm": needle,
        "port_passes_the_needle": bore > needle,
        "port_clearance_mm": round(bore - needle, 3),
    }


def report(spec=None, faults=()):
    states = reachable(faults=faults)
    bad = violations(states)
    return {
        "faults": list(faults),
        "states": len(states),
        "violations": {k: len(v) for k, v in bad.items()},
        "geometry": geometry(spec),
    }


def with_faults(spec=None):
    """The same check with each interlock fault injected, so the check is shown to have teeth."""
    return {
        "clean": report(spec),
        "outer_sensor_stuck_closed": report(spec, ("outer_sensor_stuck_closed",)),
        "lock_forgets_history": report(spec, ("lock_forgets_history",)),
    }
