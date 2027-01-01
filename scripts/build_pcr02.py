"""Offline viewer for both fixture traces and the corresponding MO4 public clock."""

import argparse
from base64 import b64encode
import csv
import gzip
from hashlib import sha256

import mujoco as mj
import numpy as np

from experiments.pcr.v1.ledger import KIT
from experiments.pcr.v2 import study
from experiments.pcr.v2.substeps import study as substeps
from experiments.pcr.v2.model import SPEC, build as model
from scripts.build_mo4 import clip, wire
from scripts.verify_pcr02 import verify


def geometry(kind):
    """Export the solver's mesh, joint axes, rest poses and collision geometry in mm."""
    m = model(kind)
    bodies = []
    for i in range(1, m.nbody):
        joints = []
        for j in range(m.body_jntadr[i], m.body_jntadr[i] + m.body_jntnum[i]):
            idx = int(m.jnt_qposadr[j])
            joints.append(
                [
                    mj.mjtJoint(m.jnt_type[j]).name.removeprefix("mjJNT_").lower(),
                    idx + 1,
                    m.qpos0[idx],
                    m.jnt_axis[j].tolist(),
                ]
            )
        bodies.append(
            dict(
                name=m.body(i).name,
                parent=m.body(int(m.body_parentid[i])).name,
                home=(m.body_pos[i] * 1000).tolist(),
                joints=joints,
            )
        )
    geoms = [
        dict(
            name=m.geom(i).name,
            parent=m.body(int(m.geom_bodyid[i])).name,
            type=mj.mjtGeom(m.geom_type[i]).name.removeprefix("mjGEOM_").lower(),
            pos=(m.geom_pos[i] * 1000).tolist(),
            quat=m.geom_quat[i].tolist(),
            size=(m.geom_size[i] * 1000).tolist(),
        )
        for i in range(m.ngeom)
    ]
    return dict(
        bodies=bodies,
        geoms=geoms,
        vertices=(m.mesh_vert * 1000).ravel().tolist(),
        indices=m.mesh_face.ravel().tolist(),
    )


def tracks(data):
    # Retain every 2 ms position and the six displayed readings. Full audit channels stay in npz.
    return {
        k: b64encode(gzip.compress(v[:, :26].astype("<f4").tobytes(), mtime=0)).decode()
        for k, v in data.items()
    }


def build():
    report = study.main("verify")
    folder = study.HERE / "validation"
    cases = [r for r in study.rows(folder) if r["seed"] == report["paired_seeds"][0]]
    check = verify()
    prior = study.c3.load(folder / "probes.json")
    missed = [p for p in prior if p["checks"]]
    repeated = study.c3.load(substeps.OUT / "probes.json")
    probes = [p for p in repeated if p["seed"] == check["seed"]]
    for p in missed:
        p["group"] = "original"
        probes.extend(
            [
                p,
                next(
                    q
                    for q in repeated
                    if all(q[k] == p[k] for k in ("kind", "seed", "fault"))
                ),
            ]
        )
    keys = sorted({o["track"] for r in cases + probes for o in r["operations"]})
    with np.load(folder / "contacts.npz", allow_pickle=False) as f:
        bank = tracks({k: f[k] for k in keys if k in f})
    with np.load(substeps.OUT / "contacts.npz", allow_pickle=False) as f:
        bank.update(tracks({k: f[k] for k in keys if k not in bank}))
    with (folder / "comparison.csv").open() as stream:
        pairs = list(csv.DictReader(stream))
    data = dict(
        dt=study.DT,
        spec=SPEC,
        stations=KIT["stations"],
        report=report["summary"],
        monitor=check,
        pairs=pairs,
        geometry={k: geometry(k) for k in SPEC["inserts"]},
        rooms={
            r["scene"]: clip(r, (folder / (r["scene"] + ".npz")).read_bytes())
            for r in cases
        },
        probes=probes,
        tracks=bank,
    )
    return b"window.PCR02=" + wire(data) + b";\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    dest = study.HERE / "records.js"
    raw = build()
    if parser.parse_args().check:
        if raw != dest.read_bytes():
            raise SystemExit("viewer drift")
    else:
        dest.write_bytes(raw)
    print(sha256(raw).hexdigest())
