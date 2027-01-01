"""Check the archived fixtures and viewer against MuJoCo forward kinematics."""

from base64 import b64decode
import csv
import gzip
import json
import shutil
import subprocess

import mujoco as mj
import numpy as np
import pytest

from experiments.pcr.v3.model import HERE, ROOT, cell_model
from experiments.pcr.v3.utility import tools
from scripts.build_pcr03 import build
from scripts.pcr03_live import rerun


def unpack(s):
    return json.loads(gzip.decompress(b64decode(s)))


def archive():
    raw = (HERE / "records.js").read_bytes()
    return json.loads(raw.removeprefix(b"window.PCR03=").removesuffix(b";\n"))


def test_same_orders_and_failures_are_visible():
    assert (HERE / "records.js").read_bytes() == build()
    d = archive()
    assert len(d["rooms"]) == 11 and len(d["tools"]) == 8 and len(d["probes"]) == 30
    assert len(d["pairs"]) == 33 and len(d["sweep"]) == 90
    assert all(
        r["v2"] == r["v3"] and not r["checks"] and not r["differences"]
        for r in d["pairs"]
    )
    assert all(int(r["returns"]) == 11 for r in d["pairs"] if r["v3"] == "closed")
    assert all(
        r["operations"][-1]["unexpected"]
        for r in d["probes"]
        if r["fault"] in ("narrow", "jam", "tight")
    )
    assert {
        r["operations"][-1]["reason"] for r in d["probes"] if r["fault"] == "load"
    } == {"retention", "unseated", "ok"}
    with (HERE / "validation/slots.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 360 and all(
        (r["clear"] == "True") == (r["layout"] == "pitch") for r in rows
    )
    with np.load(HERE / "validation/tracks.npz", allow_pickle=False) as raw:
        for key, s in d["tracks"].items():
            assert gzip.decompress(b64decode(s)) == raw[key].astype("<f4").tobytes()


@pytest.mark.parametrize(
    "scene,seed",
    [("fabricated", 99), ("normal", False), ("lid", -1), ("cold", 1000000000)],
)
def test_local_rejection(scene, seed):
    with pytest.raises(ValueError, match="scenario"):
        rerun(scene, seed)


def test_local_early_stop():
    d = json.loads(rerun("cold", 91703))
    assert not d["tracks"] and not d["models"]
    assert unpack(d["room"])["trial"]["status"] == "cold_unverified"


@pytest.mark.skipif(
    not shutil.which("node")
    or not (ROOT / "experiments/t03_water/node_modules/three").exists(),
    reason="requires offline viewer dependencies",
)
def test_poses_match_solver_including_reversed_mount():
    data = archive()
    samples, expected = [], []
    geometry = {key: unpack(v) for key, v in data["models"].items()}
    for r in [*data["probes"], *data["tools"]]:
        if "task" in r:
            m = tools(r["task"])[0]
            ops = [r]
        else:
            p = r["params"]
            layout = r["fault"] if r["fault"] in ("tight", "narrow") else None
            m = cell_model(
                r["kind"], tuple(p["slot"]), tuple(p["xy"]), layout, r["fault"] == "jam"
            )
            ops = r["operations"]
        d = mj.MjData(m)
        for o in ops:
            frames = np.frombuffer(
                gzip.decompress(b64decode(data["tracks"][o["track"]])), "<f4"
            ).reshape(o["steps"] + 1, -1)
            for f in frames[[0, len(frames) // 2, -1]]:
                samples.append([o["model"], f.tolist()])
                d.qpos[:] = f[1 : m.nq + 1]
                mj.mj_forward(m, d)
                expected.append(np.hstack((d.xpos * 1000, d.xmat)))
    js = """
    import {tree} from './poses.mjs';
    import {readFileSync} from 'node:fs';
    const {geometry,samples}=JSON.parse(readFileSync(0,'utf8'));
    const cache={};
    console.log(JSON.stringify(samples.map(([kind,f])=>{
      const {nodes,set}=cache[kind]??=tree(geometry[kind]);
      set(f);nodes.world.updateMatrixWorld(true);
      return Object.values(nodes).map(g=>{
        const a=g.matrixWorld.elements;
        return [12,13,14,0,4,8,1,5,9,2,6,10].map(k=>a[k]);
      });
    })));
    """
    output = subprocess.run(
        ["node", "--input-type=module", "-e", js],
        cwd=HERE,
        check=True,
        capture_output=True,
        input=json.dumps(dict(geometry=geometry, samples=samples)).encode(),
    )
    for a, b in zip(json.loads(output.stdout), expected, strict=True):
        np.testing.assert_allclose(a, b, rtol=0, atol=2e-6)


def test_backing_review_is_separate_and_tracks_match():
    from scripts import pcr03_back as back, pcr03_rib as rib
    from hashlib import sha256
    from pathlib import Path

    data = archive()
    replay = json.loads((HERE / "back-replay.json").read_bytes())
    review = json.loads((HERE / "rib-review.json").read_bytes())
    assert data["back"] == replay
    assert (
        replay["baseline"]
        == review["source"]
        == sha256((HERE / "validation/report.json").read_bytes()).hexdigest()
    )
    assert (
        replay["screening"]
        == sha256((HERE / "rib-review.json").read_bytes()).hexdigest()
    )
    for script, record in [(back, replay), (rib, review)]:
        assert (
            record["script"] == sha256(Path(script.__file__).read_bytes()).hexdigest()
        )
    for key, count in (("orders", 33), ("probes", 90), ("utility", 24)):
        rec = replay["results"][key]
        assert rec["identical"] == rec["count"] == count and not rec["changed"]
    assert review["frames"] == sum(v["frames"] for v in review["details"])
    assert len(review["details"]) == 42
    for v in review["summary"]:
        key, end = v["section"], v["end_mm"]
        assert v["stress_MPa"] == rib.stress(
            review["load_N"], review["root_mm"], end, key
        )
        assert v["blocked"] == sum(
            end in a["sections"][key]["blocked"] for a in review["details"]
        )
    assert replay["section_mm"] == list(rib.SECTIONS["back"])
    assert replay["start_x_mm"] == back.START and replay["end_x_mm"] == back.END


def test_candidate_adds_one_fixed_solid_and_no_active_axis():
    from scripts import pcr03_back as back
    from experiments.pcr.v3 import model

    def assemble(fn):
        root, world, act, eq = model.setup("projection")
        fn(world, act, eq, model.PARK)
        return mj.MjModel.from_xml_string(model.tostring(root, encoding="unicode"))

    old, new = assemble(model.head), assemble(back.reinforced_head)
    assert old.ngeom + 1 == new.ngeom and old.nu == new.nu and old.nq == new.nq
    rib = new.geom("back_rib")
    assert rib.bodyid[0] == new.body("head").id
    np.testing.assert_allclose(
        rib.pos * 1000, [(back.START + back.END) / 2, 0, model.HEAD["nose_z"] + back.UP]
    )
    np.testing.assert_allclose(
        2 * rib.size * 1000, [back.END - back.START, back.WIDTH, back.HEIGHT]
    )
