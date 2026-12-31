"""Measure internal fits outside the contact masks. Export the solver solids to Three.js."""

from itertools import combinations
import json
import math
import mujoco as mj
from rig import HERE, V, Y, FRONT, X, T, rig


def shapes(id, drop):
    m = rig(id, drop)
    solids = []
    for i in range(m.ngeom):
        g = m.geom(i)
        parent = m.body(g.bodyid[0]).name
        if (
            parent.startswith("L1")
            or (
                parent == "world"
                and (".guide" in g.name or ".rail" in g.name or ".rib" in g.name)
            )
            or parent == "tray"
        ):
            size = g.size[:2] if g.type[0] == mj.mjtGeom.mjGEOM_CYLINDER else g.size
            solids.append(
                dict(
                    name=g.name,
                    body=parent,
                    xyz=(g.pos * 1000).round(5).tolist(),
                    size=(size * 1000).round(5).tolist(),
                )
            )
    return solids


def measure(drop):
    m = rig("gl250", drop)
    d = mj.MjData(m)
    solids = [m.geom(i) for i in range(m.ngeom)]
    fits = {}
    pairs = 0
    overlaps = {}
    for car in range(3):
        k = 5 * car
        n = f"L{car+1}"
        members = [g for g in solids if m.body(g.bodyid[0]).name.startswith(n)]
        shoes = [g for g in members if ".jaw" in g.name or ".shoe" in g.name]
        rails = [g for g in solids if g.name.startswith((n + ".rib", n + ".rail"))]
        stage = [(a.id, b.id, a.name, b.name) for a, b in combinations(members, 2)]
        for angle, stroke in (
            [(0, v) for v in range(-330, 331, 5)]
            + [(v, 0) for v in range(1, 91)]
            + [(90, v) for v in range(-320, 321, 5)]
        ):
            d.qpos[k : k + 5] = [
                Y(3) * 0.001,
                math.radians(angle),
                stroke / 3000,
                stroke / 1500,
                stroke / 1000,
            ]
            d.qpos[15:18] = [
                (X[car] + math.sin(math.radians(angle)) * stroke) / 1000,
                (Y(3) - T["foot"]) / 1000,
                (FRONT + math.cos(math.radians(angle)) * stroke) / 1000,
            ]
            mj.mj_fwdPosition(m, d)

            def gap(a, b):
                return mj.mj_geomDistance(m, d, a, b, 0.25, None) * 1000

            def save(name, value):
                fits[name] = min(fits.get(name, math.inf), round(value, 4))

            for a, b, na, nb in stage:
                dist = gap(a, b)
                pairs += 1
                if dist < -0.001:
                    overlaps.setdefault((na, nb), (dist, angle, stroke))
                if (
                    ".tine" in na
                    and ".tine" in nb
                    and na.split(".")[1] != nb.split(".")[1]
                ):
                    save("betweenStages", dist)
            hub = m.geom(n + ".hub").id
            save("beamToHub", gap(hub, m.geom(n + ".cross").id))
            for sx in [-1, 1]:
                for sz in [-1, 1]:
                    foot = m.geom(f"tray.foot{sx}.{sz}").id
                    save("footToHub", gap(hub, foot))
                    if stroke == 0:
                        save("centeredFootToHub", gap(hub, foot))
        for f in range(1, 6):
            d.qpos[k] = Y(f) / 1000
            mj.mj_fwdPosition(m, d)
            for a in shoes:
                for b in rails:
                    save("sliderToRail", gap(a.id, b.id))
    if overlaps:
        raise RuntimeError(overlaps)
    fits["minAxialEngagement"] = V["fork"]["length"] - 330 / 3
    return dict(drop=drop, internalPairsTested=pairs, clearanceMM=fits)


def main():
    result = {"fits": [measure(h) for h in (0, 8)], "solids": {}}
    for h in (0, 8):
        result["solids"][str(h)] = shapes("gl250", h)
    result["liners"] = {
        key: [s for s in shapes(key, 0) if ".liner" in s["name"]]
        for key in V["liner"]["heights"]
    }
    print(result["fits"])
    (HERE / "assembly.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
