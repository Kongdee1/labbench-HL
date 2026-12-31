"""Sample dry clearances in OpenCascade. The lid angle is prescribed, not predicted."""

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import platform
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import cadquery as cq
import numpy as np
import OCP

from ..v4 import assembly as base
from ..v4.verify import crowding
from .assembly import ARC, EAR_Y, Cell, HERE, blade, sweep


def window_review(cell):
    # Generous free centering without load. The plate stays vertical throughout.
    ring = base.box(0, 0, 0, 11, 1.5, 8).cut(base.box(0, 0, 0, 7, 3, 3.6))
    tab = next(p.shape for p in cell.parts if p.name == "tab")
    hits = []
    for a in range(ARC + 1):
        rotation = cell.transforms(angle=a)["lid"]
        center = rotation @ [0, EAR_Y, cell.axis_z, 1]
        vol = (
            ring.translate(tuple(center[:3]))
            .intersect(base.placed(tab, rotation))
            .Volume()
        )
        if vol > 1e-5:
            hits.append([a, round(vol, 5)])
    return hits


def validate_step(path, count):
    solids = cq.importers.importStep(str(path)).solids().vals()
    assert len(solids) == count and all(s.isValid() for s in solids)
    return sha256(path.read_bytes()).hexdigest()


def review(job):
    name, out = job
    cell = Cell(name)
    shapes = {p.name: p.shape for p in cell.parts}
    assert all(s.isValid() and s.Volume() > 0 for s in shapes.values())
    assert all(p.group != "rocker" for p in cell.parts)
    keys = [{"lift": i} for i in (0, 56)]
    frames = [{"lift": i} for i in range(57)]
    if cell.ep:
        keys = [
            dict(angle=a, closing=b)
            for b in (True, False)
            for a in (0, 30, 55, 90, ARC)
        ]
        frames = list(sweep()) + list(sweep(True))
        keys.extend([frames[0], frames[-1], list(sweep())[-1], list(sweep(True))[0]])
    checks = [dict(pose=k, overlaps=crowding(cell, k)) for k in keys]
    distances = {}
    wrist = []
    tangent = 0
    shell_discrepancies = []

    def measure(label, d):
        distances[label] = min(d, distances.get(label, float("inf")))

    fixture = cq.Compound.makeCompound(
        [p.shape for p in cell.parts if p.group == "fixture"]
    )
    for state in frames:
        t = cell.transforms(**state)
        assert np.array_equal(t["carrier"][:3, :3], np.eye(3))
        arm = base.placed(shapes["blade"], t["carrier"])
        wrist.append(float(t["carrier"][2, 3] + cell.flange))
        measure("fixture", arm.distance(fixture))
        if cell.plate:
            for part in ("plate_skirt", "plate_body"):
                measure("plate", arm.distance(base.placed(shapes[part], t["object"])))
            continue
        for part in ("barrel", "keep_mouth"):
            measure(part, arm.distance(shapes[part]))
        for part in ("keep_liner", "lid_shell", "tab"):
            other = base.placed(shapes[part], t["lid"])
            d = arm.distance(other)
            if part == "lid_shell":
                # In the lid frame the round nose is parallel to the cylinder rim.
                # OCC can report zero for skew trimmed faces in world coordinates.
                local = base.placed(arm, np.linalg.inv(t["lid"]))
                clearance = local.distance(shapes[part])
                if abs(clearance - d) > 1e-5:
                    volume = arm.intersect(other).Volume()
                    shell_discrepancies.append(
                        dict(
                            state=state,
                            world_mm=round(d, 6),
                            local_mm=round(clearance, 6),
                            overlap_mm3=volume,
                        )
                    )
                    assert volume < 1e-5
                if not state.get("gap"):
                    # Independent witness in the x=0 section: outer rim to R2 nose.
                    expected = np.hypot(abs(EAR_Y) - 6.5, 2.0) - 2.0
                    assert min(abs(d - expected), abs(clearance - expected)) < 1e-5
                    clearance = float(expected)
                elif abs(clearance - d) > 1e-5:
                    # During entry/exit both axes move. Require agreement.
                    raise ValueError((state, d, clearance))
                measure(part, clearance)
            elif part != "tab":
                measure(part, d)
            elif state.get("gap"):
                measure("entry_exit_tab", d)
            else:
                assert d < 1e-6 and arm.intersect(other).Volume() < 1e-5
                tangent += 1
    offsets = {"separated": 0, "penetrating": 0, "tangent": 0}
    if cell.ep:
        for key in keys:
            for shift in np.concatenate((np.eye(3), -np.eye(3))) * 0.5:
                t = cell.transforms(**key, offset=shift)
                arm = base.placed(shapes["blade"], t["carrier"])
                measure("offset_mouth", arm.distance(shapes["keep_mouth"]))
                measure(
                    "offset_liner",
                    arm.distance(base.placed(shapes["keep_liner"], t["lid"])),
                )
                if "gap" not in key:
                    ear = base.placed(shapes["tab"], t["lid"])
                    if arm.distance(ear) > 1e-6:
                        offsets["separated"] += 1
                    elif arm.intersect(ear).Volume() > 1e-5:
                        offsets["penetrating"] += 1
                    else:
                        offsets["tangent"] += 1
    dest = out / (name + ".step")
    count = cell.export(dest)
    report = dict(
        name=name,
        nominal=len(frames),
        tangent=tangent,
        keyframes=checks,
        min_mm={k: round(v, 5) for k, v in distances.items()},
        wrist_z_mm=[round(min(wrist), 4), round(max(wrist), 4)],
        shell_discrepancies=shell_discrepancies,
        offset_ear=offsets if cell.ep else None,
        solids=count,
        sha256=validate_step(dest, count),
    )
    if name == "ep15":
        report["window_interference_deg_mm3"] = window_review(cell)
    print(
        name,
        report["min_mm"],
        offsets,
        [c for c in checks if c["overlaps"]],
        flush=True,
    )
    assert not any(c["overlaps"] for c in checks)
    assert min(distances.values()) > 0
    assert min(wrist) >= base.Z_RANGE[0] and max(wrist) <= base.Z_RANGE[1]
    return report


def publish(out):
    part = out / "blade.step"
    cq.exporters.export(blade(), str(part))
    digest = validate_step(part, 1)
    with ProcessPoolExecutor(max_workers=4) as pool:
        assemblies = list(
            pool.map(review, [(name, out) for name in ("ep15", "ep20", "p96", "p384")])
        )
    sources = [
        "v3/parts.toml",
        "v4/assembly.py",
        "v4/verify.py",
        "v5/assembly.py",
        "v5/verify.py",
    ]
    report = dict(
        python=platform.python_version(),
        cadquery=cq.__version__,
        ocp=OCP.__version__,
        numpy=np.__version__,
        seed=None,
        blade_sha256=digest,
        assemblies=assemblies,
        sources={
            s: sha256((HERE.parent / s).read_bytes()).hexdigest() for s in sources
        },
    )
    data = json.dumps(report, indent=2) + "\n"
    (HERE / "clearance.json").write_text(data)
    (HERE / part.name).write_bytes(part.read_bytes())
    with ZipFile(HERE / "labbench-v5-step.zip", "w", ZIP_DEFLATED) as archive:
        for step in sorted(out.glob("*.step")):
            archive.write(step, step.name)
        archive.writestr("clearance.json", data)


if __name__ == "__main__":
    with TemporaryDirectory() as d:
        publish(Path(d))
