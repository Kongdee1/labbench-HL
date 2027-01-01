"""Local PCR01 simulator for the fixed digital classroom case. No device interface."""

import argparse
from http.server import HTTPServer
import json

from experiments.pcr.v1 import study
from scripts.build_pcr01 import sample
from scripts.mo4_live import Viewer


def rerun(scene, seed):
    if scene not in study.CASES or type(seed) is not int or not 0 <= seed <= 999999999:
        raise ValueError("scenario")
    row, evidence = study.trial((seed, scene, True))
    if row["checks"]:
        raise ValueError("audit")
    return json.dumps(sample(row, evidence.__getitem__)).encode()


BASE = "/experiments/pcr/v1/"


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
            "guide34.csv",
            "freeze.json",
            "validation/summary.csv",
            "validation/report.json",
            "validation/transfers.csv",
            "validation/trials.jsonl.gz",
            "trial.py",
            "optics.py",
            "audit.py",
        )
    } | {
        "/README.md",
        "/docs/capabilities/style.css",
        "/library/assemblies/pcr-v1.json",
        "/library/review-pcr-v1.json",
        "/experiments/mobile_order/v4/README.md",
        "/experiments/mobile_order/v4/lab.css",
        "/scripts/pcr01_reference.py",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8385)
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
