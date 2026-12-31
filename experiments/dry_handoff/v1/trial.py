"""Run one randomized scenario. A second order never resets the physics state."""

from pathlib import Path
import hashlib
import json
import time

from PIL import Image
import mujoco as mj
import numpy as np

from .isolation import isolated
from .judge import COLLISION, WRONG, contact_map, evaluate
from .physics import DT, HIGH, LOW, create, photo, ramp, sample

LIMIT = 36_000


def run_leg(model, data, scene, leg, policy, sha, folder):
    start, end = (scene.start, scene.end) if leg == 0 else (scene.end, scene.start)
    image = photo(model, data, scene, end, leg)
    Image.fromarray(image).save(folder / f"{leg}.png")
    signals = contact_map(model)
    q = np.empty((LIMIT + 1, model.nq))
    vel = np.empty((LIMIT + 1, 6))
    flags = np.zeros(LIMIT + 1, dtype=np.uint8)
    cmd = np.array([data.ctrl[0], data.ctrl[1], data.ctrl[2], data.ctrl[3] * 2])
    commands = []
    elapsed = 0

    def record(t):
        q[t] = data.qpos
        vel[t] = data.qvel[5:11]
        if data.ncon:
            pairs = data.contact.geom
            flags[t] = np.bitwise_or.reduce(signals[pairs[:, 0], pairs[:, 1]])

    record(0)
    with isolated(policy, sha) as query:
        status = "timeout"
        for _ in range(21):
            # Only encoder readings and a first RGB observation are passed down.
            j = q[elapsed, [1, 0, 2, 3, 4]]
            j[3:] = np.mean(j[3:])
            try:
                goal, wait, status = query(elapsed * DT, j, image)
                if (goal < LOW).any() or (goal > HIGH).any() or not 0 <= wait <= 1:
                    raise ValueError
            except (OSError, ValueError):
                status = "protocol"
                break
            if status != "move":
                break
            if len(commands) >= 20:
                status = "timeout"
                break
            setpoints = ramp(cmd, goal, wait)
            commands.append([*map(float, goal), wait])
            cmd = goal
            for controls in setpoints:
                if elapsed == LIMIT:
                    status = "timeout"
                    break
                data.ctrl[:] = controls
                mj.mj_step(model, data)
                mj.mj_fwdPosition(
                    model, data
                )  # align contact bits with integrated state
                elapsed += 1
                record(elapsed)
                if flags[elapsed] & (COLLISION | WRONG):
                    status = "interlock"
                    break
            if status != "move":
                break

    q, vel, flags = q[: elapsed + 1], vel[: elapsed + 1], flags[: elapsed + 1]
    result = evaluate(scene, start, end, status, len(commands), q, vel, flags)
    digest = hashlib.sha256()
    for array in (image, q, vel, flags):
        digest.update(array.tobytes())
    np.savez(folder / f"{leg}.npz", q=q, vel=vel, flags=flags)
    result.update(direction=start + end, commands=commands, digest=digest.hexdigest())
    return result


def trial(params):
    policy, sha, ident, case, out = params
    started = time.monotonic()
    scene = sample(**case)
    folder = Path(out) / ident
    folder.mkdir()
    model, data = create(scene)
    legs = [run_leg(model, data, scene, 0, policy, sha, folder)]
    if legs[0]["ok"] and legs[0]["expected"] == "done":
        mj.mj_forward(model, data)
        legs.append(run_leg(model, data, scene, 1, policy, sha, folder))
    result = dict(
        **case,
        sha256=sha,
        case_id=ident,
        legs=legs,
        ok=all(r["ok"] for r in legs),
        wall_s=round(time.monotonic() - started, 4),
    )
    (folder / "run.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
