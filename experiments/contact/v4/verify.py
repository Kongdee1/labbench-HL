"""Discrete OCC assembly review, not physics or seal qualification."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import json
import hashlib
import platform
from pathlib import Path

import cadquery as cq

from .assembly import Cell, HERE, PARTS, SLACK, SWEEP, OPEN, Z_RANGE, placed


def crowding(cell, state):
    poses = cell.transforms(**state)
    items = []
    for part in cell.parts:
        if part.group.startswith("keep"):
            continue
        shape = placed(part.shape, poses[part.group])
        items.append((part.name, shape, shape.BoundingBox()))
    hits = []
    for (name, a, b), (other, c, d) in combinations(items, 2):
        if any(
            min(getattr(b, k + "max"), getattr(d, k + "max"))
            - max(getattr(b, k + "min"), getattr(d, k + "min"))
            < 1e-6
            for k in "xyz"
        ):
            continue
        vol = a.intersect(c).Volume()
        if vol > 1e-5:
            hits.append((name, other, round(vol, 6)))
    return hits


def stations(c):
    if c.ep:
        for a in (0, SWEEP):
            for i in range(9):
                yield dict(angle=a, approach=OPEN * i / 8)
        for play in (SLACK, -SLACK):
            for angle in range(0, 111, 2):
                yield dict(angle=angle, play=play)
    elif c.screw:
        for spread in (0, 1, 2, 3):
            yield dict(spread=spread)
        for i in range(49):
            yield dict(angle=i * 15, rise=8 * i / 48)
        for lift in range(1, 17):
            yield dict(angle=720, rise=8, lift=lift)
        yield dict(rise=12)
    else:
        for h in range(57):
            yield dict(lift=h)


def keyframes(c):
    if c.ep:
        return [
            {},
            {"angle": 55, "play": SLACK},
            {"angle": 110, "play": -SLACK},
            {"angle": 110, "approach": OPEN},
            {"approach": OPEN},
        ]
    if c.screw:
        return [
            {},
            {"spread": 3},
            {"angle": 165, "rise": 3},
            {"angle": 720, "rise": 8, "lift": 16},
            {"rise": 12},
        ]
    return [{}, {"lift": 56}]


def review(job):
    name, out = job
    c = Cell(name)
    assert all(p.shape.isValid() and p.shape.Volume() > 0 for p in c.parts)
    hits = [{"state": state, "overlaps": crowding(c, state)} for state in keyframes(c)]
    groups = {}
    for p in c.parts:
        groups.setdefault(p.group, []).append(p.shape)
    tools = (
        ["carrier", "finger", "rocker"]
        if not c.screw
        else ["float", "carrier", "jaw1", "jaw-1", "rotor"]
    )
    compounds = {
        k: cq.Compound.makeCompound(shapes)
        for k, shapes in groups.items()
        if k in tools + ["fixture", "keep_fixed", "keep_moving"]
    }
    metrics = {}

    def measure(label, shape, other):
        gap = shape.distance(other)
        metrics[label] = min(gap, metrics.get(label, 1e6))

    strokes = []
    nominal = list(stations(c))

    def evaluate(state, label):
        pos = c.transforms(**state)
        parts = {k: placed(obj, pos[k]) for k, obj in compounds.items()}
        strokes.append(c.flange + pos["carrier"][2, 3])
        if not c.plate:
            for key in ("keep_fixed", "keep_moving"):
                measure(label + "station_to_" + key, parts["fixture"], parts[key])
        for tool in tools:
            for key in ("keep_fixed", "keep_moving", "fixture"):
                if key in parts:
                    measure(label + key, parts[tool], parts[key])

    for s in nominal:
        evaluate(s, "nominal_")
    if not c.plate:
        # +/-0.5 mm on each axis separately, not a simultaneous tolerance bound.
        for state in keyframes(c):
            for sign in [-0.5, 0.5]:
                for i in range(3):
                    offset = [0.0, 0.0, 0.0]
                    offset[i] = sign
                    evaluate(state | dict(offset=offset), "offset_")
    assert min(strokes) >= Z_RANGE[0] and max(strokes) <= Z_RANGE[1]
    if c.screw:
        assert c.gap - 3 >= 6.5 and c.gap - 3 + 3 <= 21.5
    dest = out / (name + ".step")
    count = c.export(dest)
    imported = cq.importers.importStep(str(dest))
    solids = imported.solids().vals()
    assert len(solids) == count and all(s.isValid() for s in solids)
    result = dict(
        name=name,
        solid_count=count,
        keyframes=hits,
        sampled_poses=len(strokes),
        nominal_poses=len(nominal),
        wrist_z_mm=[round(min(strokes), 3), round(max(strokes), 3)],
        minimum_mm={k: round(v, 5) for k, v in metrics.items()},
        step_sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
    )
    print(name, result["minimum_mm"], [v for v in hits if v["overlaps"]], flush=True)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=False, parents=True)
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(review, [(n, a.out) for n in PARTS]))
    report = dict(
        stage="public deterministic geometry",
        python=platform.python_version(),
        cadquery=cq.__version__,
        hashes={
            str(f.relative_to(HERE.parent)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in [
                HERE / "assembly.py",
                HERE / "verify.py",
                HERE / "DESIGN.md",
                HERE.parent / "v3/parts.toml",
            ]
        },
        assemblies=results,
    )
    (a.out / "clearance.json").write_text(json.dumps(report, indent=2) + "\n")
    if any(
        any(k["overlaps"] for k in r["keyframes"]) or min(r["minimum_mm"].values()) <= 0
        for r in results
    ):
        raise SystemExit("Review collisions before release")
