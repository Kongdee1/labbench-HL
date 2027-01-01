"""Three loaded carts in the same MuJoCo world, with independent per-step checks."""

from random import Random
from itertools import combinations
from functools import lru_cache
import mujoco as mj
import numpy as np

from .traffic import HOME, COLUMNS, DT, MAX_HOLD, OUTLINE, Arbiter
from .geometry import xml

SCENES = ("opposing", "shared", "rounds", "pause", "blocked")


def plan(seed, scene):
    if scene not in SCENES:
        raise ValueError(scene)
    rng = Random(seed)
    col = rng.randrange(3)
    arrivals = [rng.randrange(0, 220) for _ in HOME]
    destinations = {
        "opposing": [2, 1, 0],
        "shared": [col] * 3,
        "rounds": [1, 2, 0],
        "pause": [0, 2, 1],
        "blocked": [2, 1, 0],
    }[scene]
    plans = [[goal, -1] for goal in destinations]
    if scene == "rounds":
        for i, row in enumerate(plans):
            row.extend([(i + 2) % 3, -1])
    return plans, arrivals


@lru_cache
def model():
    return mj.MjModel.from_xml_string(xml())


def separation(centres):
    """Minimum horizontal gap between enclosing rectangles at every integration step."""
    size = np.subtract(OUTLINE[2:], OUTLINE[:2])
    return np.minimum.reduce(
        [
            np.linalg.norm(
                np.maximum(0, np.abs(centres[:, i] - centres[:, j]) - size), axis=1
            )
            for i, j in combinations(range(3), 2)
        ]
    )


def check(record, path, loads):
    problems = []
    contacts = record["contacts"]
    if contacts:
        problems.append("unexpected_contact")
    clearance = separation(path)
    if not np.isfinite(clearance).all() or np.min(clearance) < 0.05:
        problems.append("clearance")
    if (
        not np.isfinite(loads).all()
        or np.max(np.abs(loads[:, :, 2] - 0.87)) > 0.001
        or np.max(np.linalg.norm(loads[:, :, :2] - path, axis=2)) > 0.004
    ):
        problems.append("load")
    if np.any(path < [-0.12, -3.22]) or np.any(path > [3.52, 0.05]):
        problems.append("range")
    completed = [[] for _ in HOME]
    active = {}
    peak = 0
    idle_since = [0, 0, 0]
    ready = list(record["ready"])
    paused = False
    for e in record["events"]:
        i, t, slot = e["cart"], e["t"], e["slot"]
        action = e["event"]
        if action == "hold":
            paused = True
        if action == "grant":
            if (
                paused
                or t < ready[i]
                or t - ready[i] != e["wait"]
                or np.max(
                    np.abs(path[idle_since[i] : t + 1, i] - path[idle_since[i], i])
                )
                > 0.0006
            ):
                problems.append("ungated_motion")
            if (
                i in active
                or (active and not record["parallel"])
                or e["wait"] < 0
                or (slot >= 0 and slot in active.values())
            ):
                problems.append("admission")
            active[i] = slot
            peak = max(len(active), peak)
        if action in ("dock", "park"):
            pos = HOME[i] if slot < 0 else (COLUMNS[slot], 0.0)
            if active.pop(i, None) != slot or np.max(np.abs(path[t, i] - pos)) > 0.0006:
                problems.append("arrival")
            completed[i].append(slot)
            idle_since[i] = t
            ready[i] = t + 250
    for i, ts in enumerate(idle_since):
        if i not in active and np.max(np.abs(path[ts:, i] - path[ts, i])) > 0.0006:
            problems.append("unstowed")
    holds = [e for e in record["events"] if e["event"] == "hold"]
    if record["scene"] == "blocked":
        if not record["stopped"] or len(holds) != 1 or holds[0]["cart"] not in active:
            problems.append("isolation")
    elif active or record["stopped"] or completed != record["plans"]:
        problems.append("incomplete")
    if record["scene"] in ("pause", "blocked"):
        pauses = [e for e in record["events"] if e["event"] == "pause"]
        ends = [e for e in record["events"] if e["event"] in ("resume", "hold")]
        if len(pauses) != 1 or len(ends) != 1:
            problems.append("signal")
        else:
            t, i = pauses[0]["t"], pauses[0]["cart"]
            finish = ends[0]["t"]
            if (
                finish - t != (MAX_HOLD if holds else 600)
                or np.max(np.abs(path[t : finish + 1, i] - path[t, i])) > 0.0006
            ):
                problems.append("unbraked")
    record.update(
        issues=problems,
        peak=peak,
        completed=sum(map(len, completed)),
        nearest=int(np.argmin(clearance)),
        min_mm=round(float(clearance.min() * 1000), 3),
        slip_mm=round(
            float(np.max(np.linalg.norm(loads[:, :, :2] - path, axis=2)) * 1000), 4
        ),
    )
    return clearance


def run(seed, scene, parallel=True, record=False):
    plans, ready = plan(seed, scene)
    control = Arbiter(plans, ready, parallel)
    m = model()
    d = mj.MjData(m)
    d.ctrl[:] = np.ravel(HOME)
    mj.mj_step(m, d, nstep=100)
    # Keep verification data separate from the controller. The planner only sees joint encoders.
    cart = [m.body(f"cart{i}").id for i in range(3)]
    load = [m.body(f"load{i}").id for i in range(3)]
    pairs = {
        tuple(sorted((m.geom(f"load{i}").id, m.geom(f"nest{i}").id))) for i in range(3)
    }
    budget = 160000
    position = np.empty((budget + 1, 6, 3))
    ids = cart + load
    position[0] = d.xpos[ids]
    blocking = None
    contacts = []
    t = 0
    while t < budget:
        if not control.active and (control.stopped or not any(control.pending)):
            break
        if t % 10 == 0:
            control.refresh(d.sensordata)
            control.admit(t)
        finished = []
        for i, trip in control.active.items():
            if scene in ("pause", "blocked") and blocking is None and trip.segment == 1:
                blocking = i
                control.events.append(dict(t=t, event="pause", cart=i, slot=trip.slot))
            permit = True
            if i == blocking and trip.paused < (600 if scene == "pause" else MAX_HOLD):
                permit = False
            if i == blocking and trip.paused == 600 and scene == "pause":
                control.events.append(dict(t=t, event="resume", cart=i, slot=trip.slot))
                blocking = -1
            if i == blocking and trip.paused == MAX_HOLD:
                if not control.stopped:
                    control.events.append(
                        dict(t=t, event="hold", cart=i, slot=trip.slot)
                    )
                    control.stopped = True
                continue
            target, end = trip.advance(permit)
            d.ctrl[2 * i : 2 * i + 2] = target
            if end:
                finished.append(i)
        if control.stopped and len(control.active) == 1:
            break
        mj.mj_step(m, d)
        t += 1
        position[t] = d.xpos[ids]
        observed = {tuple(sorted(pair)) for pair in d.contact.geom.tolist()}
        if (
            observed != pairs
            or min(d.xmat[load[0], 8], d.xmat[load[1], 8], d.xmat[load[2], 8]) < 0.998
        ):
            contacts.append(dict(t=t, pairs=sorted(observed)))
            break
        for i in finished:
            control.arrived(t, i, d.sensordata[2 * i : 2 * i + 2])
    path = position[: t + 1, :3, :2]
    loads = position[: t + 1, 3:]
    out = dict(
        seed=seed,
        scene=scene,
        parallel=parallel,
        plans=plans,
        ready=ready,
        events=control.events,
        contacts=contacts,
        stopped=control.stopped,
        steps=t,
        seconds=round(t * DT, 3),
        wait=round(sum(e.get("wait", 0) for e in control.events) * DT, 3),
    )
    clearance = check(out, path, loads)
    if record:
        sample = np.unique(
            np.r_[
                np.arange(0, t + 1, 20),
                out["nearest"],
                t,
                [e["t"] for e in control.events],
            ]
        )
        out["frames"] = (
            np.column_stack(
                (
                    sample,
                    path[sample].reshape(-1, 6),
                    loads[sample].reshape(-1, 9),
                    clearance[sample],
                )
            )
            .round(6)
            .tolist()
        )
    return out
