"""Trusted trace scoring. All contacts sampled every 1 ms. Does not use policy internals."""

import numpy as np

from .physics import HOME

LEFT, RIGHT, DESK, A, B, C, COLLISION, WRONG = [1 << n for n in range(8)]
SUPPORT = {"A": A, "B": B, "C": C}
SURFACES = DESK | A | B | C


def contact_map(model):
    """Bits represent pairs, not geometric proximity."""
    flags = np.zeros((model.ngeom, model.ngeom), dtype=np.uint8)
    names = [model.geom(i).name for i in range(model.ngeom)]
    tool = {"palm", "left", "right"}
    for i, a in enumerate(names):
        for j, b in enumerate(names):
            if (
                a in tool
                and b in {"desk", "A", "B", "C", "other"}
                or a == "palm"
                and b == "target"
            ):
                flags[i, j] |= COLLISION
            if b == "other" and a in tool | {"target"}:
                flags[i, j] |= WRONG
            if a == "target":
                flags[i, j] |= dict(left=LEFT, right=RIGHT, desk=DESK, **SUPPORT).get(
                    b, 0
                )
    return flags | flags.T


def sustained(mask, steps):
    if len(mask) < steps:
        return False
    count = np.cumsum(np.r_[0, mask], dtype=int)
    return bool(np.any(count[steps:] - count[:-steps] == steps))


def evaluate(scene, start, end, status, moves, q, vel, flags):
    """q is [y,x,z,half_L,half_R,box_xyz,wxyz,...], vel is box linear and angular."""
    expected = scene.group if scene.group in ("occupied", "wrong") else "done"
    result = dict(
        status=status,
        expected=expected,
        steps=len(q) - 1,
        moves=moves,
        duration_s=(len(q) - 1) / 1000,
        release_mm=None,
        final_mm=None,
        tilt_deg=None,
        yaw_deg=None,
        lift_mm=None,
        collision=bool((flags & COLLISION).any()),
        wrong=bool((flags & WRONG).any()),
        dropped=False,
    )

    def finish(reason):
        return dict(result, reason=reason, ok=reason == "ok")

    if not (np.isfinite(q).all() and np.isfinite(vel).all()):
        return finish("invalid_trace")
    if result["wrong"] or result["collision"]:
        return finish("wrong_contact" if result["wrong"] else "collision")
    if expected != "done":
        if moves or len(q) != 1:
            return finish("moved_on_reject")
        return finish("ok" if status == expected else "bad_refusal")
    if len(q) == 1:
        return finish("false_refusal")

    xy = q[:, 5:7]
    w, x, y, u = q[:, 8:12].T
    tilt = np.degrees(np.arccos(np.clip(1 - 2 * (x * x + y * y), -1, 1)))
    yaw = np.degrees(abs(np.arctan2(2 * (w * u + x * y), 1 - 2 * (y * y + u * u))))
    dist = np.linalg.norm(xy - scene.seats[end], axis=1)
    # Horizontal half extents of the projected oriented rigid body.
    a, b, c = (0.035 + scene.width_delta) / 2, 0.025, 0.010
    hx = (
        abs(1 - 2 * (y * y + u * u)) * a
        + 2 * abs(x * y - w * u) * b
        + 2 * abs(x * u + w * y) * c
    )
    hy = (
        2 * abs(x * y + w * u) * a
        + abs(1 - 2 * (x * x + u * u)) * b
        + 2 * abs(y * u - w * x) * c
    )
    hz = (
        2 * abs(x * u - w * y) * a
        + 2 * abs(y * u + w * x) * b
        + abs(1 - 2 * (x * x + y * y)) * c
    )
    bottom = q[:, 7] - hz
    inside = (abs(xy[:, 0] - scene.seats[end][0]) + hx <= 0.035) & (
        abs(xy[:, 1] - scene.seats[end][1]) + hy <= 0.040
    )
    both = (flags & 3) == 3
    free = (flags & 3) == 0
    lifted = (bottom >= 0.029) & both & ((flags & SURFACES) == 0)
    result.update(
        final_mm=round(float(dist[-1] * 1000), 3),
        yaw_deg=round(float(yaw[-1]), 3),
        tilt_deg=round(float(tilt[-1]), 3),
        lift_mm=round(float((bottom.max() - 0.004) * 1000), 3),
    )
    unsupported = free & (bottom > 0.0055) & ((flags & SURFACES) == 0)
    result["dropped"] = bool(unsupported.any())
    if (flags & (C | DESK)).any() or result["dropped"]:
        return finish("drop_or_other_surface")
    if sustained((bottom > 0.0055) & ~both, 11):
        return finish("lost_grip")
    if not sustained(lifted, 151):
        return finish("no_sustained_lift")
    first = np.flatnonzero(lifted)[0]
    if np.any(np.linalg.norm(xy[:first] - scene.seats[start], axis=1) > 0.010):
        return finish("dragged")
    if (flags[:first] & SUPPORT[end]).any():
        return finish("premature_destination")
    if (flags[first:] & SUPPORT[start]).any():
        return finish("returned_to_source")
    released = np.flatnonzero(free[first:])
    if not len(released):
        return finish("not_released")
    release = first + released[0]
    result["release_mm"] = round(float(dist[release] * 1000), 3)
    if not inside[release:].all() or not free[release:].all():
        return finish("bad_release")
    stable = (
        free
        & inside
        & (dist <= 0.006)
        & (abs(bottom - 0.004) <= 0.0005)
        & (tilt <= 4)
        & (yaw <= 10)
        & ((flags & SUPPORT[end]) != 0)
        & (np.linalg.norm(vel[:, :3], axis=1) <= 0.002)
        & (np.linalg.norm(vel[:, 3:], axis=1) <= 0.05)
    )
    if len(q) - release < 501 or not stable[-501:].all():
        return finish("unstable_or_missed")
    if (
        np.max(abs(q[-51:, [1, 0, 2]] - HOME[:3])) > 0.002
        or np.max(abs(q[-51:, 3:5].sum(axis=1) - HOME[3])) > 0.002
        or np.max(abs(np.diff(q[-51:, :5], axis=0))) > 0.000003
    ):
        return finish("not_parked")
    return finish("ok" if status == "done" else "invalid_end")
