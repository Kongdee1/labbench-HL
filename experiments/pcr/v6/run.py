"""Execute complete digital orders or isolated dry contact challenges."""

from dataclasses import asdict
import io
import numpy as np
from PIL import Image
from ..v5 import study as s
from ..v5.model import Fit
from .model import AGE
from .trial import RackTrial
from .cell import Cell
from .audit import check
from . import bench


def orders(v, cases):
    cache = {}
    result = []
    for p in cases:
        job = RackTrial(p["seed"], p["scene"], v, p["record"])
        job.cache = cache
        r = job.play()
        r["variant"] = v
        r["checks"] = check(r, job.tracks, job.pixels)
        proof = {}
        if p["record"]:
            proof[p["scene"] + ".npz"] = s.mo4.replay(job.w)
        if job.pixels is not None:
            buf = io.BytesIO()
            Image.fromarray(job.pixels).save(buf, format="PNG")
            r["image"] = f"image-{p['seed']}-{p['scene']}.png"
            proof[r["image"]] = buf.getvalue()
        result.append((r, job.tracks, proof))
    return result


def fixture(v, p):
    k = p["kind"]
    raw = Fit(**p["raw"]) if "raw" in p else s.fit_for(p["fit_name"], p["seed"])
    kwargs = {
        key: p[key]
        for key in ("hz", "pose", "slip", "channel", "wear", "accumulate")
        if key in p
    }
    c = Cell(
        k,
        s.fixture(p["seed"], k, p["zone"]),
        v,
        p["loads"],
        p["fault"],
        raw,
        p["delay_ms"],
        **kwargs,
    )
    ops, tracks = [], []
    r = dict(
        p,
        variant=v,
        params=c.params,
        fit=asdict(c.fit),
        input_fit=asdict(raw),
        steps=0,
        operations=ops,
    )
    seq = ["place"] + ["open", "close"] * p.get("count", 2) + ["return"]
    for i, name in enumerate(seq):
        frames = []
        before = c.d.ctrl.copy()
        try:
            for _ in c.run(name, frames=frames):
                pass
        except PermissionError as e:
            r["stop"] = dict(
                reason=str(e),
                reference=c.reference,
                depth_mm=c.wear,
                travel_mm=float(1000 * np.linalg.norm(c.d.ctrl - before)),
                plate=c.d.mocap_pos[0].tolist(),
                quaternion=c.d.mocap_quat[0].tolist(),
            )
            break
        tracks.append(np.asarray(frames, np.float32))
        ops.append(dict(index=i, t=r["steps"], vessel=k, station="fixture", **c.last))
        r["steps"] += c.last["steps"]
        if c.last["reason"] != "ok":
            break
        if c.accumulate and name == "close" and c.visits % AGE["interval"] == 0:
            c.age_block()
    r["checks"] = check(r, tracks)
    return r, tracks, {}


def witnesses(v, tools, origin, poles):
    utility, pull, static, frequency = [], [], [], []
    tracks = {}

    def store(group, pair):
        r, f = pair
        r["track"] = s.c3.sha(f.tobytes())
        tracks[r["track"]] = f
        group.append(r)

    for task, offset in tools:
        store(utility, bench.utility(task, v, offset))
    for k in s.SPEC["rack"]:
        for missing in [False, True]:
            store(pull, bench.pull(v, k, origin, missing))
    for n in (5, 10, 20, 28):
        for axis in ("bend", "side"):
            static.append(s.bench.compliance(v, n, axis))
    for hz in poles:
        frequency.extend(bench.response(v, hz))
    return dict(utility=utility, pull=pull, static=static, frequency=frequency), tracks


def solve(args):
    fn, v, *spec = args
    if fn == "trials":
        return orders(v, *spec)
    if fn == "witness":
        return witnesses(v, *spec)
    return [fixture(v, *spec)]
