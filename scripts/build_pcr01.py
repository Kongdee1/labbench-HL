"""Package the first paired public validation set for the offline PCR01 viewer."""

import argparse
from base64 import b64encode
from hashlib import sha256
import gzip
import json

from experiments.pcr.v1 import optics, study
from experiments.pcr.v1.ledger import KIT
from scripts.build_mo4 import clip, wire


def sample(r, read):
    return dict(
        blob=clip(r, read(r["scene"] + ".npz")),
        image=b64encode(read(r["image"])).decode() if "image" in r else "",
    )


def build():
    study.main("verify")
    folder = study.HERE / "validation"
    report = json.loads((folder / "report.json").read_text())
    with gzip.open(folder / "trials.jsonl.gz") as stream:
        rows = [json.loads(line) for line in stream]
    data = dict(
        dt=report["dt_s"],
        kit=KIT,
        report=report["summary"],
        guide=optics.reference(),
        samples={
            r["scene"]: sample(r, lambda name: (folder / name).read_bytes())
            for r in rows
            if r["seed"] == report["seed"]
        },
    )
    return b"window.PCR01=" + wire(data) + b";\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    dest = study.HERE / "records.js"
    raw = build()
    if args.check:
        if raw != dest.read_bytes():
            raise SystemExit("PCR01 viewer data drifted")
    else:
        dest.write_bytes(raw)
    print(sha256(raw).hexdigest())
