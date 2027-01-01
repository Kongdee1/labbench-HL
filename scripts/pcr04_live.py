"""Local PCR01 v4 dry contact simulator. No device interface."""

import argparse
from http.server import HTTPServer
import json

from experiments.pcr.v4 import study
from experiments.pcr.v1.trial import CASES
from scripts.build_pcr04 import bank, clip
from scripts.mo4_live import Viewer


def rerun(scene, seed):
    if not isinstance(scene, str):
        raise ValueError("scenario")
    variant, _, scene = scene.partition("/")
    if (
        variant not in study.VARIANTS
        or scene not in CASES
        or type(seed) is not int
        or not 0 <= seed <= 999999999
    ):
        raise ValueError("scenario")
    row, frames, blob = study.trial((variant, seed, scene, True))
    if row["checks"]:
        raise ValueError("audit")
    lookup = {o["track"]: f for o, f in zip(row["operations"], frames, strict=True)}
    assets = bank([row], [], [], lookup.__getitem__, variant)
    return json.dumps(dict(room=clip(row, blob[scene + ".npz"]), **assets)).encode()


BASE = "/experiments/pcr/v4/"


class Laboratory(Viewer):
    base = BASE
    simulate = staticmethod(rerun)
    files = (
        {
            BASE + name
            for name in (
                "index.html",
                "lab.css",
                "app.js",
                "records.js",
                "README.md",
                "PROTOCOL.md",
                "freeze.json",
                "development/report.json",
                "validation/report.json",
                "validation/start.json",
                "model.py",
                "cell.py",
                "motion.py",
                "study.py",
                "audit.py",
                "bench.py",
                "trial.py",
                "utility.py",
                "capture.png",
                "mechanical-review.json",
                "back.png",
            )
        }
        | {
            BASE + "validation/" + v + "/" + name
            for v in study.VARIANTS
            for name in (
                "probes.csv",
                "actions.csv",
                "utility.csv",
                "pull.csv",
                "compliance.csv",
                "comparison.csv",
                "trials.jsonl.gz",
                "probes.jsonl.gz",
                "tracks.npz",
            )
        }
        | {
            "/README.md",
            "/docs/capabilities/style.css",
            "/experiments/mobile_order/v4/lab.css",
            "/library/assemblies/pcr-v4.json",
            "/library/parts/pcr-v4.csv",
            "/library/review-pcr-v4.json",
            "/experiments/pcr/v3/records.js",
            "/experiments/pcr/v3/README.md",
            "/experiments/pcr/v3/PROTOCOL.md",
            "/experiments/pcr/v3/validation/probes.csv",
            "/experiments/t03_water/package.json",
            "/experiments/pcr/v3/validation/report.json",
            "/experiments/contact/v6/parameters.json",
            "/library/models/pcr-v4/mapping.csv",
            "/library/models/pcr-v4/solids.json",
            "/scripts/pcr04_cad.py",
            "/scripts/pcr04_parts.py",
            "/scripts/pcr04_review.py",
            "/library/models/pcr-v4/shapes.json",
            "/scripts/pcr04_live.py",
            "/scripts/build_pcr04.py",
        }
        | {
            "/library/models/pcr-v4/" + p.name
            for p in (study.ROOT / "library/models/pcr-v4").glob("*.step")
        }
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8388)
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
