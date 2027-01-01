"""Single read, direct transit, immediate receipt only."""


def fit(spec, frames):
    f = frames[0]
    return bool(
        f
        and f["axes"] == spec["axes"]
        and abs(f["pitch"] - spec["pitch"]) < 0.08
        and f["guarded"]
        and f["referenced"]
        and f["brake_ready"]
        and f["gripper"] == spec["gripper"]
    )


def plan(scan):
    if not scan["free"]:
        return []
    return [scan["start"], scan["end"]]


def release(request, packet, attempt):
    if not packet or packet["id"] != request["id"] or packet["state"] != "done":
        return "hold"
    return "commit" if packet["released"] and packet["result"] else "hold"
