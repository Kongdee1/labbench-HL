"""Export measured geometry, contact runs and exact job results for offline use."""

import argparse
import csv
import gzip
from hashlib import sha256
import io
import json
from base64 import b64encode
from PIL import Image
import numpy as np
import mujoco as mj
from experiments.device_handoff.v3 import study as h3
from experiments.mobile_order.v3 import study as mo
from experiments.mobile_order.v3_1 import study as gated
from scripts.build_mo2 import pack, wire


def records(folder, filename):
    with gzip.open(folder / filename) as f:
        return [json.loads(line) for line in f]


def geometry(folder):
    m = mj.MjModel.from_xml_path(str(folder / "fleet.xml"))
    return [
        [
            m.geom(i).name,
            m.body(int(m.geom_bodyid[i])).name,
            *m.geom_pos[i],
            *m.geom_size[i],
            *m.geom_rgba[i, :3].astype(float).round(3),
        ]
        for i in range(m.ngeom)
    ]


def build():
    h3.main("verify")
    gated.main("verify")
    folder = mo.HERE / "validation"
    queues = records(h3.HERE / "validation", "batches.jsonl.gz")
    trips = records(folder, "fleet.jsonl.gz")
    orders = records(folder, "records.jsonl.gz")
    clips = {}
    with np.load(folder / "wrist.npz") as archive:
        for row in orders:
            if row["seed"] != orders[0]["seed"]:
                continue
            for raw, stamp in zip(archive[row["mode"]], row["images"], strict=True):
                if sha256(raw.tobytes()).hexdigest() != stamp["sha"]:
                    raise ValueError("frame mismatch")
                buf = io.BytesIO()
                Image.fromarray(raw).save(buf, format="PNG")
                stamp["png"] = b64encode(buf.getvalue()).decode()
            clips[row["mode"]] = pack(row)

    def table(path):
        with path.open() as f:
            return list(csv.DictReader(f))

    data = dict(
        geometry=geometry(folder),
        report=mo.verify("validation"),
        extra=gated.verify("validation"),
        frames=clips,
        fleet=pack([r for r in trips if "frames" in r]),
        queues=pack(queues),
        stock=table(folder / "stock.csv"),
        scores=table(h3.HERE / "validation/scores.csv"),
    )
    return b"const LAB=" + wire(data) + b";\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    target = mo.HERE / "records.js"
    content = build()
    if cli.parse_args().check:
        if target.read_bytes() != content:
            raise SystemExit("rebuild MO3 data")
    else:
        target.write_bytes(content)
