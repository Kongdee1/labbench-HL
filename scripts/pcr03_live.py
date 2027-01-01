"""Local PCR01 v3 dry contact simulator. No device interface."""

import argparse
from http.server import HTTPServer
import json

from experiments.pcr.v3 import study
from experiments.pcr.v1.trial import CASES
from scripts.build_pcr03 import bank, clip
from scripts.mo4_live import Viewer


def rerun(scene, seed):
    if scene not in CASES or type(seed) is not int or not 0 <= seed <= 999999999:
        raise ValueError("scenario")
    row, frames, blob = study.trial((seed, scene, True))
    if row["checks"]:
        raise ValueError("audit")
    lookup = {o["track"]: f for o, f in zip(row["operations"], frames, strict=True)}
    assets = bank([row], [], [], lookup.__getitem__)
    return json.dumps(dict(room=clip(row, blob[scene + ".npz"]), **assets)).encode()


BASE = "/experiments/pcr/v3/"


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
            "validation/slots.csv",
            "validation/utility.csv",
            "utility.py",
            "head.png",
            "rack.png",
            "dense.png",
            "rib.png",
            "development/report.json",
            "validation/probes.jsonl.gz",
            "rib-review.json",
            "back-replay.json",
            "freeze.json",
            "validation/comparison.csv",
            "validation/report.json",
            "validation/tracks.npz",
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
        "/library/assemblies/pcr-v3.json",
        "/experiments/pcr/v2/README.md",
        "/experiments/pcr/v2/PROTOCOL.md",
        "/experiments/pcr/v2/model.py",
        "/experiments/pcr/v2/rig.mjs",
        "/experiments/contact/v5/README.md",
        "/experiments/contact/v5/blade.step",
        "/experiments/contact/v6/README.md",
        "/experiments/contact/v6/parameters.json",
        "/experiments/contact/v7/README.md",
        "/scripts/pcr03_rib.py",
        "/scripts/pcr03_back.py",
        "/scripts/build_pcr03.py",
        "/scripts/pcr03_live.py",
        "/library/review-pcr-v3.json",
        "/experiments/mobile_order/v4/README.md",
        "/experiments/mobile_order/v4/lab.css",
        "/library/review-pcr-v2.json",
        "/experiments/contact/v5/output/playwright/blade.png",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8387)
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
