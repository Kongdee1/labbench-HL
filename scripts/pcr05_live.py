"""Local PCR01 v5 dry contact simulator. No device interface."""

import argparse
from http.server import HTTPServer
import json

from experiments.pcr.v5 import study
from experiments.pcr.v1.trial import CASES
from scripts.build_pcr05 import bank, clip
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


BASE = "/experiments/pcr/v5/"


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
                "sweep-round.js",
                "sweep-back.js",
                "v4-witness.csv",
                "mechanical-review.json",
                "feedback.py",
                "strength.py",
                "development-cases.csv",
                "back.png",
                "assembly-corners.csv",
                "encoder/report.json",
                "encoder/stops.csv",
                "encoder/approaches.csv",
                "combined/report.json",
                "combined/start.json",
                "combined/probes.csv",
                "combined/repeat.csv",
                "combined/comparison.csv",
                "combined/independent.csv",
                "supplement/report.json",
                "supplement/cases.csv",
                "supplement/cycles.csv",
                "supplement/trials.jsonl.gz",
                "supplement/tracks.npz",
            )
        }
        | {
            BASE + "validation/" + v + "/" + name
            for v in study.VARIANTS
            for name in (
                "probes.csv",
                "actions.csv",
                "utility.csv",
                "repeat.csv",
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
            "/library/assemblies/pcr-v5.json",
            "/library/parts/pcr-v5.csv",
            "/library/review-pcr-v5.json",
            "/experiments/pcr/v4/records.js",
            "/experiments/pcr/v4/README.md",
            "/experiments/pcr/v4/PROTOCOL.md",
            "/experiments/pcr/v4/validation/back/probes.csv",
            "/experiments/pcr/v4/validation/round/probes.csv",
            "/scripts/pcr05_baseline.py",
            "/scripts/pcr05_corners.py",
            "/scripts/pcr05_recheck.py",
            "/scripts/pcr05_joint.py",
            "/scripts/pcr05_encoder.py",
            "/library/review-pcr-v4.json",
            "/library/assemblies/pcr-v4.json",
            "/experiments/pcr/v3/PROTOCOL.md",
            "/experiments/t03_water/package.json",
            "/experiments/pcr/v4/validation/report.json",
            "/experiments/contact/v6/parameters.json",
            "/library/models/pcr-v5/mapping.csv",
            "/library/models/pcr-v5/solids.json",
            "/scripts/pcr05_cad.py",
            "/scripts/pcr05_parts.py",
            "/scripts/pcr05_review.py",
            "/library/models/pcr-v5/shapes.json",
            "/scripts/pcr05_live.py",
            "/scripts/build_pcr05.py",
        }
        | {
            "/library/models/pcr-v5/" + p.name
            for p in (study.ROOT / "library/models/pcr-v5").glob("*.step")
        }
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8389)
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
