"""Loopback-only viewer for dry mechanics. Replay by exact ID or recompute an isolated fixture."""

import argparse
from http.server import ThreadingHTTPServer
import json
from urllib.parse import urlsplit
from threading import BoundedSemaphore
from experiments.pcr.v6 import study
from experiments.pcr.v6.matrix import KINDS, LOADS
from experiments.pcr.v6.model import HERE, DRIVE, AGE
from experiments.pcr.v6.run import fixture
from scripts.mo4_live import Viewer, ROOT
from scripts.build_pcr06 import catalog, load_case, package

BASE = "/experiments/pcr/v6/"
LIMIT = BoundedSemaphore(2)


def rerun(scene, seed):
    if (
        type(seed) is not int
        or not 0 <= seed <= 999999999
        or not isinstance(scene, str)
    ):
        raise ValueError("scenario")
    v, k, index, hz, microns, shift = scene.split("/")
    i, hz, depth = int(index), int(hz), int(microns) / 1000
    if (
        v not in ("back", "round")
        or k not in KINDS
        or not 0 <= i < len(LOADS)
        or hz not in DRIVE["sweep_hz"]
        or depth not in [0, *AGE["depths_mm"]]
        or shift not in ("fixed", "slip", "miss", "jam", "blind", "offset")
    ):
        raise ValueError("fixture")
    p = dict(
        seed=seed,
        kind=k,
        loads=LOADS[i],
        hz=hz,
        wear=depth,
        fit_name="nominal",
        zone="middle",
        group="live",
        fault=shift if shift in ("miss", "jam") else "load",
        delay_ms=1,
    )
    if shift == "slip":
        p.update(slip=[0.11, 0, 0, 0], expect="datum")
    if shift == "blind":
        p.update(channel="blind", expect="datum")
    if shift == "offset":
        p.update(pose=[0.03, -0.015, 0, 0])
    if depth >= AGE["reject_mm"] and shift != "blind":
        p["expect"] = "wear"
    with LIMIT:
        row, frames, _ = fixture(v, p)
        bank = {}
        for o, f in zip(row["operations"], frames, strict=True):
            key = o["track"] = study.c3.sha(f.tobytes())
            bank[key] = f
        payload = package(row, bank, "live", v)
        return json.dumps(payload, allow_nan=False, separators=(",", ":")).encode()


class Laboratory(Viewer):
    base = BASE
    simulate = staticmethod(rerun)
    files = set()
    ids = set()

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        path = urlsplit(self.path).path
        if path.startswith(BASE + "trace/"):
            code = path.removeprefix(BASE + "trace/")
            if code not in self.ids:
                return self.send_error(404)
            data = load_case(code)
            return self.result(
                json.dumps(data, allow_nan=False, separators=(",", ":")).encode(),
                "application/json",
            )
        return super().do_GET()


def configure(dev=False):
    Laboratory.ids = {
        r["id"]
        for r in catalog(("development",) if dev else ("public", "independent", "v5"))
    }
    Laboratory.files = {
        "/" + str(path.relative_to(ROOT))
        for path in HERE.rglob("*")
        if path.is_file()
        and path.suffix
        in {".html", ".css", ".js", ".md", ".json", ".csv", ".png", ".py"}
    }
    Laboratory.files.update(
        {
            "/README.md",
            "/library/parts/pcr-v6.csv",
            "/library/parts/pcr-v6-register.csv",
            "/library/review-pcr-v6.json",
            "/library/assemblies/pcr-v6.json",
            "/experiments/pcr/v5/README.md",
            "/experiments/pcr/v5/PROTOCOL.md",
            "/library/models/pcr-v5/mapping.csv",
            "/scripts/pcr06_response.py",
            "/scripts/pcr06_review.py",
            "/scripts/build_pcr06.py",
            "/scripts/pcr06_live.py",
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8390)
    parser.add_argument("--development", action="store_true")
    args = parser.parse_args()
    if not args.development:
        study.main("verify")
    configure(args.development)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Laboratory) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
