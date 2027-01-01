"""Pack identical MuJoCo bodies, dry tracks and first paired room clocks for PCR01 v3."""

import argparse
from base64 import b64encode
import csv
import gzip
from hashlib import sha256

import mujoco as mj
import numpy as np

from experiments.pcr.v1.ledger import KIT
from experiments.pcr.v3 import study, utility
from scripts.build_mo4 import pack
from experiments.pcr.v3.model import SPEC, cell_model
from scripts.build_mo4 import clip, wire


def geometry(m):
    """Export the solver's mesh, joint axes, rest poses and collision geometry in mm."""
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
                quat=m.body_quat[i].tolist(),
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


def bank(records, probes, tools, read):
    models = {}
    traces = {}

    def track(o):
        key = o["track"]
        if key not in traces:
            f = read(key)
            traces[key] = b64encode(
                gzip.compress(f.astype("<f4").tobytes(), mtime=0)
            ).decode()

    for r in records + probes:
        for o in r["operations"]:
            track(o)
            p = r["fixtures"][o["vessel"]] if "fixtures" in r else r["params"]
            fault = r.get("fault")
            dense = fault if fault in ("tight", "narrow") else None
            key = f'{o["kind"]}-{p["slot"][0]}-{p["slot"][1]}-{dense}-{fault=="jam"}'
            o["model"] = key
            if key not in models:
                models[key] = pack(
                    geometry(
                        cell_model(
                            o["kind"],
                            tuple(p["slot"]),
                            tuple(p["xy"]),
                            dense,
                            fault == "jam",
                        )
                    )
                )
    for t in tools:
        track(t)
        t["model"] = t["task"]
        models[t["task"]] = pack(geometry(utility.tools(t["task"])[0]))
    return dict(models=models, tracks=traces)


def build():
    report = study.main("verify")
    folder = study.HERE / "validation"
    jobs = [r for r in study.rows(folder) if r["seed"] == report["paired_seeds"][0]]
    probes = [p for p in study.read_probes(folder) if p["seed"] == report["probe_seed"]]
    tools = [t for t in study.c3.load(folder / "utility.json") if not t["shift_mm"]]
    with np.load(folder / "tracks.npz", allow_pickle=False) as f:
        assets = bank(jobs, probes, tools, f.__getitem__)
    with (folder / "comparison.csv").open() as f:
        pairs = list(csv.DictReader(f))
    with (folder / "probes.csv").open() as f:
        sweep = list(csv.DictReader(f))
    back = study.c3.load(study.HERE / "back-replay.json")
    if any(group["count"] != group["identical"] for group in back["results"].values()):
        raise ValueError("Backing comparison requires distinct contact tracks")
    data = dict(
        back=back,
        dt=study.DT,
        spec=SPEC,
        stations=KIT["stations"],
        summary=report["summary"],
        pairs=pairs,
        sweep=sweep,
        tools=tools,
        probes=probes,
        rooms={
            r["scene"]: clip(r, (folder / (r["scene"] + ".npz")).read_bytes())
            for r in jobs
        },
        **assets,
    )
    return b"window.PCR03=" + wire(data) + b";\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    dest = study.HERE / "records.js"
    raw = build()
    if parser.parse_args().check:
        if raw != dest.read_bytes():
            raise SystemExit("PCR01 v3 data drift")
    else:
        dest.write_bytes(raw)
    print(sha256(raw).hexdigest())
