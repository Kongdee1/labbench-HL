"""Loopback-only viewer and optional interactive resimulation using a public two-order batch."""

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from mimetypes import guess_type
from urllib.parse import urlsplit
from experiments.capabilities.v3.channel import channel
from experiments.mobile_order.v4 import study
from experiments.mobile_order.v4.room import CASES, simulate
from scripts.build_mo4 import clip

ROOT = study.c3.ROOT
BASE = "/experiments/mobile_order/v4/"
FILES = {
    BASE + p
    for p in (
        "index.html",
        "lab.css",
        "app.js",
        "records.js",
        "README.md",
        "PROTOCOL.md",
        "room.py",
        "world.py",
        "judge.py",
        "device.py",
        "freeze.json",
        "validation/comparisons.csv",
        "validation/orders.csv",
        "validation/report.json",
        "validation/runs.jsonl.gz",
        "validation/clearance.json",
    )
}
FILES.update(
    {
        "/docs/capabilities/style.css",
        "/README.md",
        "/library/review-mobile-v4.json",
        "/library/assemblies/mobile-v4.json",
        "/experiments/mobile_order/v3/README.md",
        "/experiments/device_handoff/v3/README.md",
        "/scripts/mo4_live.py",
        "/scripts/build_mo4.py",
    }
)


def rerun(scene, seed):
    if scene not in CASES or type(seed) is not int or not 0 <= seed <= 999999999:
        raise ValueError("scenario")
    _, ref, _, _ = next(study.suite("development", study.DEV))
    with channel(study.c3.frozen()) as step:
        world, r = simulate(step, study.inputs(ref), scene, seed, True)
    study.compare(r, ref)
    r.update(kind="room", replay="", live=True)
    return clip(r, study.replay(world)).encode()


class Viewer(BaseHTTPRequestHandler):
    base = BASE
    files = FILES
    simulate = staticmethod(rerun)

    def allowed(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def result(self, data, mime):
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        path = urlsplit(self.path).path
        if path == "/":
            self.send_response(303)
            self.send_header("Location", self.base + "index.html")
            self.end_headers()
            return
        if path not in self.files:
            return self.send_error(404)
        mime = guess_type(path)[0] or "application/octet-stream"
        if mime.startswith("text/"):
            mime += "; charset=utf-8"
        self.result((ROOT / path[1:]).read_bytes(), mime)

    def do_POST(self):
        if (
            not self.allowed()
            or self.headers.get("Origin") != "http://" + self.headers["Host"]
            or self.path != self.base + "simulate"
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 1 <= n <= 128:
                raise ValueError("size")
            req = json.loads(self.rfile.read(n))
            if not isinstance(req, dict) or set(req) != {"scene", "seed"}:
                raise ValueError("input")
            payload = self.simulate(**req)
        except (ValueError, TypeError):
            return self.send_error(400)
        self.result(payload, "text/plain")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=8384, type=int)
    args = parser.parse_args()
    study.main("verify")
    # Use the process main thread for MuJoCo's offscreen OpenGL context.
    with HTTPServer(("127.0.0.1", args.port), Viewer) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
