"""Export MO4 contact geometry, event streams, frame deltas and wrist evidence."""

import argparse
from base64 import b64encode
import gzip
import io
import json
from hashlib import sha256
import numpy as np
from PIL import Image
from experiments.mobile_order.v4 import study
from experiments.mobile_order.v4.model import HERE, model, X, DT
from scripts.build_mo2 import pack, wire


def geometry(layout):
    m, _ = model(tuple(map(tuple, layout)))
    return [
        [
            m.geom(i).name,
            m.body(int(m.geom_bodyid[i])).name,
            *m.geom_pos[i],
            *m.geom_size[i],
            *m.geom_rgba[i, :3].astype(float).round(4),
        ]
        for i in range(m.ngeom)
    ]


def clip(r, blob):
    with np.load(io.BytesIO(blob), allow_pickle=False) as archive:
        t = archive["t"]
        q = archive["q"].astype(float)
        if (
            t[0] != 0
            or t[-1] != r["steps"]
            or not (np.diff(t) > 0).all()
            or q.shape != (len(t), 21 + 7 * len(r["layout"]))
            or not np.isfinite(q).all()
        ):
            raise ValueError("frame alignment")
        a = np.column_stack((t, np.rint(q * 1e6))).astype(np.int32)
        a[1:] = np.diff(a, axis=0)
        photos = []
        for stamp, image in zip(archive["stamps"], archive["rgb"], strict=True):
            stream = io.BytesIO()
            Image.fromarray(image).save(stream, format="PNG")
            photos.append([int(stamp), b64encode(stream.getvalue()).decode()])
        if [x[0] for x in photos] != [
            e["t"] for e in r["events"] if e["event"] == "scan"
        ]:
            raise ValueError("wrist stamps")
    return pack(
        dict(
            trial=r,
            photos=photos,
            geometry=geometry(r["layout"]),
            frames=a.tolist(),
            sha=sha256(blob).hexdigest(),
        )
    )


def build():
    study.main("verify")
    folder = HERE / "validation"
    with gzip.open(folder / "runs.jsonl.gz") as stream:
        rows = [json.loads(line) for line in stream]
    data = dict(
        dt=DT,
        x=X,
        report=study.verify("validation")["overall"],
        survey=study.survey(),
        samples={},
        outcomes=[],
    )
    for r in rows:
        if r["replay"]:
            data["samples"][r["replay"]] = clip(
                r, (folder / (r["replay"] + ".npz")).read_bytes()
            )
        if r["kind"] == "room":
            data["outcomes"].append(
                {
                    k: r[k]
                    for k in (
                        "scene",
                        "seed",
                        "closed",
                        "seconds",
                        "triple_s",
                        "evac_s",
                        "resume_s",
                        "finish_s",
                    )
                }
            )
    return b"window.MO4=" + wire(data) + b";\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    dest = HERE / "records.js"
    raw = build()
    if args.check:
        if raw != dest.read_bytes():
            raise SystemExit("MO4 viewer data drifted")
    else:
        dest.write_bytes(raw)
    print(sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
