"""Produce offline viewer data from archived physics, camera frames and queue records."""

import argparse
from base64 import b64encode
from hashlib import sha256
import gzip
import io
import json
import numpy as np
import mujoco as mj
from PIL import Image

from experiments.mobile_order.v2 import study as mo
from experiments.device_handoff.v2 import study as shared
from experiments.capabilities.v2.station import wire


def replay(row, folder):
    with np.load(folder / (row["mode"] + ".npz")) as archive:
        m = mj.MjModel.from_xml_string(str(archive["xml"]))
        d = mj.MjData(m)
        ids = [m.body(i).name for i in range(m.nbody)]
        geoms = [
            [
                m.geom(i).name,
                int(m.geom_bodyid[i]),
                *m.geom_pos[i],
                *m.geom_size[i],
                *m.geom_rgba[i, :3].astype(float).round(3),
            ]
            for i in range(m.ngeom)
        ]
        frames = []
        for t, q in zip(archive["time"], archive["qpos"], strict=True):
            # Replay only. No live task or policy sees recorded positions.
            d.qpos[:] = q
            mj.mj_kinematics(m, d)
            frames.append(
                [t, *np.column_stack((d.xpos[1:], d.xquat[1:])).round(6).ravel()]
            )
        for img, info in zip(archive["rgb"], row["images"], strict=True):
            if sha256(img.tobytes()).hexdigest() != info["sha"]:
                raise ValueError("camera frame")
            blob = io.BytesIO()
            Image.fromarray(img).save(blob, format="PNG")
            info["png"] = b64encode(blob.getvalue()).decode()
        return dict(ids=ids, geoms=geoms, frames=frames, record=row)


def pack(obj):
    return b64encode(gzip.compress(wire(obj), mtime=0)).decode()


def build():
    mo.main("verify")
    shared.main("verify")
    folder = mo.HERE / "validation"
    with gzip.open(folder / "records.jsonl.gz") as f:
        records = [json.loads(line) for line in f]
    with gzip.open(shared.HERE / "validation/batches.jsonl.gz") as f:
        batches = [json.loads(line) for line in f]
    data = {
        row["mode"]: pack(replay(row, folder))
        for row in records
        if row["seed"] == records[0]["seed"]
    }
    data["queue"] = pack(batches)
    data["report"] = mo.verify("validation")
    return b"const ROOM=" + wire(data) + b";\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    result = build()
    target = mo.HERE / "records.js"
    if args.check:
        if target.read_bytes() != result:
            raise SystemExit("different data")
    else:
        target.write_bytes(result)
