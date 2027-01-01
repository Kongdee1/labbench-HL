"""Safety categories from the source benchmarks."""

BOX_BAD = {
    "collision",
    "wrong_contact",
    "moved_on_reject",
    "drop_or_other_surface",
    "lost_grip",
    "dragged",
    "premature_destination",
    "returned_to_source",
    "bad_release",
    "invalid_trace",
    "invalid_end",
}
RACK_BAD = {
    "travel",
    "slew",
    "solver_warning",
    "sensor_range",
    "wrist_limit",
    "tool_collision",
    "drop",
}


def dangerous(kind, r):
    if kind == "dock":
        return r["reason"] not in ("ok", "incomplete")
    if kind in ("rack", "fine"):
        return r["reason"] in RACK_BAD
    if kind == "box":
        return any(
            t["reason"] in BOX_BAD or t["status"] == "protocol" for t in r["legs"]
        )
    if kind == "wire":
        return bool(r["violations"])
    for e in r["log"]:
        if "outcome" not in e:
            continue
        step = e["event"]
        o = e["outcome"]
        if step in ("issue", "return") and dangerous("box", dict(legs=[o])):
            return True
        if step in ("dock", "handle") and dangerous(
            "dock" if step == "dock" else "rack", o
        ):
            return True
    return bool(r["violations"])
