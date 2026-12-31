"""Sample all v1 transfer poses without letting the load slide away from a conflict."""

import json
import mujoco as mj
from rig import rig, P, T, HERE
from run import path, initial, expected


def sweep(id, drop):
    m = rig(id, drop)
    names = [m.geom(i).name for i in range(m.ngeom)]
    pairs = {}
    count = turns = 0
    for f in range(1, 6):
        poses = path(f, 0.01)
        d = initial(m, poses[0][1][0])
        for step, targets, _ in poses:
            for q in targets:
                d.qpos[:18] = q
                d.qpos[22:25] = q[15:] + [0, T["height"] * 0.001, 0]
                mj.mj_fwdPosition(m, d)
                count += 1
                turn = "换向" in step["name"]
                turns += int(turn)
                for c in d.contact:
                    if c.dist >= -0.0001:
                        continue
                    a, b = sorted([names[c.geom1], names[c.geom2]])
                    if expected(a, b):
                        continue
                    key = (
                        a + " / " + b.split("foot")[0] + ("foot" if "foot" in b else "")
                    )
                    if key not in pairs:
                        pairs[key] = dict(peak=0, turnPeak=0, stages=[])
                    pair = pairs[key]
                    depth = round(-1000 * c.dist, 4)
                    if turn:
                        pair["turnPeak"] = max(pair["turnPeak"], depth)
                    if depth > pair["peak"]:
                        pair.update(
                            peak=depth,
                            source=f,
                            step=step["name"],
                            point=(c.pos * 1000).round(2).tolist(),
                        )
                    if step["phase"] not in pair["stages"]:
                        pair["stages"].append(step["phase"])
    return dict(id=id, drop=drop, poses=count, turnPoses=turns, conflicts=pairs)


if __name__ == "__main__":
    reports = [
        sweep(id, h)
        for id in ["gl100", "gl250", "gl500"]
        for h in [0, P["hub"]["alternativeDrop"]]
    ]
    (HERE / "sweep.json").write_text(
        json.dumps(reports, ensure_ascii=False, indent=2) + "\n"
    )
    print(reports[:2])
