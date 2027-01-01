"""Evaluate the ten driven joints and two free bodies. No viewer dependencies."""

import base64
import gzip
import json
import math
import subprocess

import mujoco as mj
import numpy as np

from speed import velocity_peaks
from model import ARM, HERE, L, PARTS, SITES, build, slot


def plans():
    return json.loads(subprocess.check_output(["node", "commands.js"], cwd=HERE))


def commands(q, dt):
    pieces = q["pieces"]
    # Align checks to the start of the solver step, including the last held frame.
    ts = np.arange(math.ceil(q["duration"] / dt) + 1) * dt
    start = np.array([s["t"] for s in pieces])
    index = np.searchsorted(start, ts, side="right") - 1
    width = np.array([s["dt"] for s in pieces])[index]
    u = np.clip((ts - start[index]) / width, 0, 1)[:, None]
    initial = np.array([s["start"] for s in pieces])[index]
    target = np.array([s["end"] for s in pieces])[index]
    ctrl = initial + (target - initial) * u**3 * (10 + u * (-15 + 6 * u))
    # Piecewise vertical command only. Leave the other axes and every
    # evaluation mask unchanged. There is no control of a free body's pose.
    for i, part in enumerate(pieces):
        close = part.get("takeUp", 0)
        if not close:
            continue
        idx = index == i
        low, high = sorted([part["start"][3], part["end"][3]])
        elapsed = ts[idx] - start[i]
        if part["end"][3] == low:
            elapsed = part["dt"] - elapsed

        def smooth(time):
            v = np.clip(time, 0, 1)
            return v**3 * (10 + v * (-15 + 6 * v))

        gap = ARM["takeup"]
        ctrl[idx, 3] = (
            low
            + gap * smooth(elapsed / close)
            + (high - low - gap) * smooth((elapsed - close) / (part["dt"] - close))
        )
    ctrl[:, 3:] *= 0.001
    return ts, index, ctrl


def classify(m):
    """Contact table. Unlisted pairs are always unexpected, including zero-force touch."""
    names = [m.geom(i).name for i in range(m.ngeom)]
    pairs = {}

    def allow(a, b, label):
        i, j = names.index(a), names.index(b)
        pairs[i, j] = pairs[j, i] = label

    for n in names:
        if m.geom_bodyid[names.index(n)] == m.body("carrier").id:
            for glass in ["glass", "neck"]:
                allow(n, glass, "bottle" if n == "plate" and glass == "glass" else "liner")
    for seat in SITES:
        allow("plate", seat, seat)
    for side in ["L", "R"]:
        for tip in ["toe", "stem"]:
            for edge in ["lip", "stop"]:
                for suffix in [""] if edge == "lip" else ["N", "S"]:
                    allow(
                        tip + side,
                        edge + side + suffix,
                        side + "hook" if tip == "toe" and edge == "lip" else "guide",
                    )
    return names, pairs


def solve(q, mu, dt, obstacle=False):
    ts, seg, ctrl = commands(q, dt)
    m = build(q, mu, dt, obstacle)
    d = mj.MjData(m)
    # Initial assembly only. After this line the solver owns every generalized position.
    d.qpos[: m.nu] = ctrl[0]
    names, pairs = classify(m)
    n = len(ts)
    pose = np.empty((n, m.nq))
    touch = np.zeros((n, 10))
    peak = np.zeros(m.nu)
    collisions = {}
    # Use elliptic-cone constraint normal (same first component as mj_contactForce).
    for k, command in enumerate(ctrl):
        d.ctrl[:] = command
        pose[k] = d.qpos
        mj.mj_step(m, d)
        np.maximum(peak, np.abs(d.actuator_force), out=peak)
        con = d.contact
        forces = d.efc_force
        contacts = touch[k]
        for j, ((a, b), addr) in enumerate(zip(con.geom.tolist(), con.efc_address.tolist())):
            tag = pairs.get((a, b))
            if tag is None:
                key = names[a] + " / " + names[b]
                if key not in collisions:
                    collisions[key] = dict(
                        pair=key,
                        t=k * dt,
                        step=q["pieces"][seg[k]]["name"],
                        pos=(con[j].pos * 1000).tolist(),
                        overlap=-1000 * con[j].dist,
                    )
                continue
            if addr < 0 or forces[addr] <= 0:
                continue
            normal = forces[addr]
            if tag in ("Lhook", "Rhook"):
                c = con[j]
                # MuJoCo contact frame points from geom 1 to geom 2.
                upward = c.frame[1] * (1 if names[a].startswith("toe") else -1)
                contacts[0 if tag == "Lhook" else 1] += normal * max(0, upward)
                contacts[9] += normal
            elif tag == "bottle":
                contacts[2] += normal
            elif tag in SITES:
                contacts[3 + SITES.index(tag)] += normal
            elif tag == "guide":
                contacts[9] += normal
            else:
                contacts[8] += normal
        if collisions and obstacle:
            break
    if obstacle:
        end = k + 1
        angle = tilt(pose[:end, 20:24])
        offset = 1000 * np.linalg.norm(pose[:end, [10, 12]] - pose[:end, [17, 19]], axis=1)
        record = dict(
            id=q["id"],
            f=q["f"],
            dt=dt,
            mu=mu,
            contacts=list(collisions.values()),
            end=k * dt,
            stepCount=end,
            peakHook=touch[:end, :2].max(),
            maxTilt=angle.max(),
            maxOffset=offset.max(),
        )
        return record, encode(ts[:end], seg[:end], pose[:end], touch[:end], angle, offset, dt)
    return evaluate(q, mu, dt, ts, seg, pose, touch, peak, m, list(collisions.values()), d.warning.number)


def tilt(quat):
    return np.degrees(np.arccos(np.clip(1 - 2 * (quat[:, 1] ** 2 + quat[:, 3] ** 2), -1, 1)))


def evaluate(q, mu, dt, ts, seg, pose, touch, peak, m, collisions, warnings):
    cp = pose[:, 10:13] * 1000
    bp = pose[:, 17:20] * 1000
    cq, bq = pose[:, 13:17], pose[:, 20:24]
    offset = np.linalg.norm((bp - cp)[:, [0, 2]], axis=1)
    angle, cangle = tilt(bq), tilt(cq)
    failures = {}

    def check(label, bad):
        indices = np.flatnonzero(bad)
        if len(indices):
            k = int(indices[0])
            failures.setdefault(
                label, dict(t=ts[k], count=len(indices), step=q["pieces"][seg[k]]["name"])
            )

    def series(field):
        return np.array([p[field] for p in q["pieces"]])[seg]

    names, holders = series("name"), series("holder")
    travel = series("travel")
    elevated = travel | (names == "关闭源抽屉") | np.char.startswith(names, "打开归还格")
    inspect = ts >= 0.2
    seated = (holders != "arm") & inspect
    seatForce = touch[:, 3:8]
    support = np.column_stack([holders == seat for seat in SITES])
    if collisions:
        failures["碰撞"] = collisions[0]
    # During take-up and set-down only the originating or receiving seat is allowed.
    permitted = support.copy()
    for i, p in enumerate(q["pieces"]):
        if p["name"] == "垂直提离":
            permitted[seg == i, SITES.index(q["pieces"][i - 1]["holder"])] = True
        if p["name"].startswith("落座"):
            permitted[seg == i, SITES.index(q["pieces"][i + 1]["holder"])] = True
    check("非预期座支撑", (seatForce * (~permitted)).sum(axis=1) > 0)
    # No support force during a free-flight interval is counted separately from guide contact.
    airborne = inspect & (seatForce.sum(axis=1) <= 0) & (touch[:, :2].sum(axis=1) <= 0)
    check("载具失去支撑", airborne)
    check("座支撑不足", seated & ((seatForce * support).sum(axis=1) <= 0))
    check("松钩后仍接触", seated & (touch[:, 9] > 0) & ~series("opening") & (names != "托钩入边"))
    check("双侧失托", elevated & (touch[:, :2].min(axis=1) <= 0))
    check("未提到位", elevated & (cp[:, 1] < 213))
    check("瓶底脱离", inspect & (touch[:, 2] <= 0))
    check("侧移", offset > 5)
    check("倾角", np.maximum(angle, cangle) > 10)
    check(
        "关节越界",
        np.any(
            (pose[:, :10] < m.jnt_range[:10, 0] - 1e-7) | (pose[:, :10] > m.jnt_range[:10, 1] + 1e-7),
            axis=1,
        ),
    )
    check("求解异常", [bool(np.any(warnings) or not np.isfinite(pose).all())])
    check("驱动力超限", [bool(np.any(peak > m.actuator_forcerange[:, 1] + 1e-7))])
    # Conservative projections of a full-OD cylinder including tilt, not just center distances.
    spec = PARTS[q["id"]]["spec"]
    height, radius = spec["height"], spec["diameter"] / 2
    w, x, y, z = bq.T
    up = np.column_stack([2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)])
    mouth = bp + height * up
    nozzle = L["nozzle"]
    error = np.linalg.norm(mouth[:, [0, 2]] - np.array([nozzle[0], nozzle[2]]), axis=1)
    tower = next(o for o in L["obstacles"] if o["name"] == "B.tower")
    face = tower["center"][2] + tower["size"][2] / 2
    gap = np.minimum(bp[:, 2], mouth[:, 2]) - radius - face
    vertical = nozzle[1] - mouth[:, 1] - 22.5 * np.hypot(up[:, 0], up[:, 2])
    atB = holders == "B"
    filling = names == "B · 固定供液"
    check("供液口偏移", filling & (error > 5))
    check("供液塔间隙", atB & (gap < 15))
    check("出口间隙", atB & (vertical < 15))
    allowed = next(p["t"] + p["dt"] for p in q["pieces"] if p["name"] == "C · 核对取回许可")
    check("未释放取回", (ts < allowed) & (holders == "C") & (touch[:, 9] > 0))
    settle = ts >= q["duration"] - 0.2
    destination = slot("O", q["to"])
    miss = np.maximum(*[np.linalg.norm(p[:, [0, 2]] - destination, axis=1) for p in [bp, cp]])
    check("末段偏离", settle & (miss > 5))
    check("末段未松钩", settle & (touch[:, 9] > 0))
    # Horizontal trajectory of the bottle base, including guide motion for the full distance.
    dist = np.linalg.norm(np.diff(bp[:, [0, 2]], axis=0), axis=1)
    transfers = []
    for i, p in enumerate(q["pieces"]):
        if p["travel"]:
            mask = seg == i
            transfers.append(
                dict(
                    t=p["t"],
                    name=p["name"],
                    minHook=touch[mask, :2].min(),
                    minY=cp[mask, 1].min(),
                    samples=int(mask.sum()),
                )
            )
    openings = []
    for i, p in enumerate(q["pieces"]):
        if p["opening"]:
            k = np.flatnonzero(seg == i)[0]
            expected = SITES.index(p["holder"])
            openings.append(dict(t=ts[k], seat=p["holder"], force=seatForce[k, expected]))
            if seatForce[k, expected] <= 0:
                failures["开启前无座支撑"] = openings[-1]
    result = dict(
        id=q["id"],
        f=q["f"],
        to=q["to"],
        mu=mu,
        dt=dt,
        duration=q["duration"],
        rawDuration=q["rawDuration"],
        legs=len(transfers),
        handoffs=0,
        dose=q["dose"],
        distance=dist[(holders == "arm")[:-1]].sum(),
        bottleDistance=dist.sum(),
        passed=not failures,
        failures=list(failures),
        first=failures,
        collisions=collisions,
        minHook=touch[elevated, :2].min(),
        peakHook=touch[:, :2].max(),
        maxTilt=angle.max(),
        maxCarrierTilt=cangle.max(),
        maxOffset=offset.max(),
        towerGap=gap[atB].min(),
        nozzleGap=vertical[atB].min(),
        headError=error[filling].max(),
        finalError=miss[settle].max(),
        samples=len(ts),
        transfer=transfers,
        release=openings,
        peakActuator=peak.tolist(),
        speed=velocity_peaks(pose, dt),
        linerPeak=touch[:, 8].max(),
        unsupportedSteps=int(airborne.sum()),
    )
    return result, encode(ts, seg, pose, touch, angle, offset, dt)


def encode(ts, seg, pose, touch, angle, offset, dt):
    # Archive every 40 ms plus command transitions. Contacts use solver data before decimation.
    pick = np.arange(0, len(ts), round(0.04 / dt))
    pick = np.unique(np.r_[pick, np.flatnonzero(np.diff(seg)) + 1, len(ts) - 1])
    seats = touch[:, 3:8]
    support = np.where(seats.max(axis=1) > 0, seats.argmax(axis=1) + 1, 0)
    scale = np.array([1e6] * 3 + [1e5] * 7 + ([1e5] * 3 + [1e6] * 4) * 2)
    frame = np.column_stack(
        [
            ts[pick] * 1e4,
            pose[pick] * scale,
            touch[pick, :3] * 1000,
            support[pick],
            angle[pick] * 1e4,
            offset[pick] * 1e4,
        ]
    )
    # Compress differences; each trace is independently seekable after a single decode.
    ints = np.rint(frame).astype("<i4")
    ints[1:] = np.diff(ints, axis=0)
    return base64.b64encode(gzip.compress(ints.tobytes(), compresslevel=5, mtime=0)).decode()


if __name__ == "__main__":
    result, trace = solve(plans()[13], 0.15, 0.001)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("Trace size", len(trace))
