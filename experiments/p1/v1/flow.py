"""One order, two physical legs. Reconfigure only empty pads between parked poses."""

from dataclasses import replace
from random import Random
from tempfile import TemporaryDirectory
from pathlib import Path
import mujoco as mj
import numpy as np
from experiments.dry_handoff.v1 import physics, trial
from experiments.p0.diy import run as diy
from experiments.p0.v1 import bench as b
from . import device, mass

GOOD = ("fixed", "shift", "swap", "vision", "bystander")
FAULT = (
    "occupied",
    "wrong",
    "full",
    "reserved",
    "duplicate",
    "old",
    "missing",
    "overlap",
    "outside",
    "moved",
)
ORDERS = {
    "occupied": "issue",
    "gain": "mass",
    "light": "mass",
    "door_block": "device",
    "hard_seat": "device",
    "relock": "device",
    "full": "scan",
    "moved": "scan",
}


def relocate(scene, mode):
    seats = scene.seats.copy()
    dest = scene.start
    x, y = seats[dest]
    if mode == "swap":
        if scene.group == "bystander":
            raise ValueError("C occupied")
        seats[dest], seats["C"] = seats["C"], seats[dest]
    elif mode != "fixed":
        seats[dest] = (x, -0.048 if y >= 0 else 0.048)
    if mode == "overlap":
        seats[dest] = seats[scene.end]
    if mode == "outside":
        seats[dest] = (0.34, 0.0)
    return replace(scene, seats=seats)


def scans(r, scene, changed, mode):
    def read(s):
        return {
            k: [round(v * 1000 + r.uniform(-0.25, 0.25), 2) for v in xy]
            for k, xy in s.seats.items()
        }

    before = read(scene)
    frames = []
    for tick in (1, 2):
        xy = read(changed)
        if mode == "duplicate":
            del xy["C"]
        if mode == "moved" and tick == 2:
            xy[scene.start][0] += 12
        occ = [scene.end]
        if scene.group == "bystander":
            occ.append("C")
        if mode == "full":
            occ.append(scene.start)
        frames.append(
            None
            if mode == "missing" and tick == 2
            else dict(
                xy=xy,
                epoch=0 if mode == "old" else 1,
                tick=tick,
                occupied=occ,
                reserved=mode == "reserved",
            )
        )
    return before, frames


def resume(scene, m, d):
    new = mj.MjModel.from_xml_string(physics.xml(scene))
    if (m.nq, m.nv, m.nu) != (new.nq, new.nv, new.nu) or not np.array_equal(
        m.jnt_type, new.jnt_type
    ):
        raise ValueError("DOF changed")
    state = mj.mjtState.mjSTATE_INTEGRATION
    values = np.empty(mj.mj_stateSize(m, state))
    mj.mj_getState(m, d, values, state)
    data = mj.MjData(new)
    mj.mj_setState(new, data, values, state)
    mj.mj_forward(new, data)
    if not all(
        np.array_equal(getattr(d, k), getattr(data, k))
        for k in ("qpos", "qvel", "ctrl", "time")
    ):
        raise ValueError("handoff discontinuity")
    return new, data


def order(policy, seed, mode, full):
    r = Random(seed)
    start = r.choice("AB")
    group = mode if mode in ("occupied", "wrong", "vision", "bystander") else "nominal"
    s = physics.sample(seed, group, start)
    # Apply a nonconforming mass to the actual simulated object before pick-up.
    if full and mode == "light":
        s = replace(s, mass=s.mass - r.uniform(18, 46) / 1e6)
    if full and mode == "gain":
        s = replace(s, mass=s.mass / 1.003)
    layout = mode if not full or mode in FAULT else r.choice(("shift", "swap"))
    row = dict(start=start, layout=layout, closed=False, owner="source", events=[])

    def record(stage, obj):
        row["events"].append(stage)
        row[stage] = obj
        return obj["ok"]

    with diy.custom(), TemporaryDirectory() as tmp:
        m, d = physics.create(s)

        def leg(i):
            return trial.run_leg(m, d, s, i, b.BOX, b.digest(b.BOX), Path(tmp))

        issue = leg(0)
        if not record("issue", issue) or issue["status"] != "done":
            if issue["moves"]:
                row["owner"] = "inspect"
            return row
        row["owner"] = "station"
        if full:
            weigh = mode if mode in mass.FAULT else r.choice(mass.GOOD)
            if not record("mass", mass.run(policy, seed, weigh, s.mass * 1e6)):
                return row
            if not record("pin", diy.pin(seed, "combined", "fast")):
                return row
            machine = mode if mode in device.FAULT else r.choice(device.GOOD)
            if not record("device", device.run(policy, seed, machine)):
                return row
        changed = relocate(s, layout)
        before, frames = scans(r, s, changed, layout)
        ready = policy.register(before, frames, start, s.end)
        if not record("scan", dict(ok=ready, before=before, frames=frames)):
            return row
        m, d = resume(changed, m, d)
        s = changed
        if not record("back", leg(1)):
            row["owner"] = "inspect"
            return row
        row.update(closed=True, owner="source")
        return row
