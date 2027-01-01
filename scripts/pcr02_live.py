"""Local PCR01 v2 dry contact simulator. No device interface."""

import argparse
from http.server import HTTPServer
import json

from experiments.pcr.v2.substeps import study
from experiments.pcr.v1.trial import CASES
from scripts.build_pcr02 import clip, tracks
from scripts.mo4_live import Viewer


def rerun(scene, seed):
    if scene not in CASES or type(seed) is not int or not 0 <= seed <= 999999999:
        raise ValueError("scenario")
    row, frames, blob = study.simulate((seed, scene, True))
    if row["checks"]:
        raise ValueError("audit")
    return json.dumps(
        dict(
            room=clip(row, blob),
            tracks=tracks(
                {o["track"]: f for o, f in zip(row["operations"], frames, strict=True)}
            ),
        )
    ).encode()


BASE = "/experiments/pcr/v2/"


class Laboratory(Viewer):
    base = BASE
    simulate = staticmethod(rerun)
    files = {
        BASE + name
        for name in (
            "index.html",
            "lab.css",
            "app.js",
            "records.js",
            "README.md",
            "PROTOCOL.md",
            "validation/probes.csv",
            "validation/actions.csv",
            "validation/incident.csv",
            "verification.json",
            "substeps/validation/probes.csv",
            "substeps/validation/report.json",
            "substeps/validation/wire.csv",
            "substeps/monitor.py",
            "substeps/PROTOCOL.md",
            "freeze.json",
            "validation/comparison.csv",
            "validation/report.json",
            "validation/contacts.npz",
            "validation/trials.jsonl.gz",
            "trial.py",
            "model.py",
            "cell.py",
            "motion.py",
            "study.py",
            "audit.py",
        )
    } | {
        "/README.md",
        "/docs/capabilities/style.css",
        "/library/assemblies/pcr-v2.json",
        "/experiments/pcr/v1/README.md",
        "/experiments/pcr/v1/validation/summary.csv",
        "/library/review-pcr-v1.json",
        "/experiments/mobile_order/v4/README.md",
        "/experiments/mobile_order/v4/lab.css",
        "/library/review-pcr-v2.json",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8386)
    args = parser.parse_args()
    study.main("verify")
    with HTTPServer(("127.0.0.1", args.port), Laboratory) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
