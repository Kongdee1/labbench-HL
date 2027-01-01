"""Check serialized jobs, public viewer geometry and local simulator boundaries."""

from base64 import b64decode
import gzip
import json
import shutil
import subprocess
import mujoco as mj
import numpy as np
import pytest

from experiments.pcr.v2.model import build as model
from experiments.pcr.v2.study import HERE, ROOT, c3
from experiments.pcr.v2.substeps.study import OUT
from scripts.verify_pcr02 import verify, report
from scripts.build_pcr02 import build
from scripts.pcr02_live import rerun


def test_serialized_identity_and_separate_probes():
    assert report()["same_serialized_trial"] == 33
    stats = verify()
    assert stats["wire_equal"] == stats["checked"] == stats["jobs"] == 33
    assert stats["room_equal"] == 11
    assert stats["fresh"]["count"] == stats["repeat"]["count"] == 40
    assert stats["fresh"]["failed"] == stats["repeat"]["failed"] == 0
    assert c3.load(HERE / "validation/report.json")["summary"]["probe_failed"] == 1
    assert (HERE / "records.js").read_bytes() == build()


@pytest.mark.parametrize(
    "scene,seed", [("other", 42), ("normal", False), ("lid", -1), ("cold", 1000000000)]
)
def test_loopback_contract(scene, seed):
    with pytest.raises(ValueError, match="scenario"):
        rerun(scene, seed)


@pytest.mark.skipif(
    not shutil.which("node")
    or not (ROOT / "experiments/t03_water/node_modules/three").exists(),
    reason="requires offline viewer build dependencies",
)
def test_viewer_uses_solver_poses():
    contents = (HERE / "records.js").read_bytes()
    data = json.loads(contents.removeprefix(b"window.PCR02=").removesuffix(b";\n"))
    samples = []
    expected = []
    with np.load(OUT / "contacts.npz") as raw:
        for r in data["probes"]:
            if r["group"] != "fresh":
                continue
            kind = r["kind"]
            m = model(kind)
            d = mj.MjData(m)
            for op in r["operations"]:
                frames = np.frombuffer(
                    gzip.decompress(b64decode(data["tracks"][op["track"]])), dtype="<f4"
                ).reshape(-1, 26)
                np.testing.assert_array_equal(frames, raw[op["track"]][:, :26])
                for f in frames[[0, len(frames) // 2, -1]]:
                    samples.append([kind, f.tolist()])
                    d.qpos[:] = f[1:20]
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
        input=c3.wire(dict(geometry=data["geometry"], samples=samples)),
    )
    np.testing.assert_allclose(json.loads(output.stdout), expected, rtol=0, atol=2e-6)
