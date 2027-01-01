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

from experiments.pcr.v4.model import HERE, ROOT, cell_model
from experiments.pcr.v4.utility import tools
from scripts.build_pcr04 import build
from scripts.pcr04_live import rerun


def unpack(s):
    return json.loads(gzip.decompress(b64decode(s)))


def archive():
    raw = (HERE / "records.js").read_bytes()
    return json.loads(raw.removeprefix(b"window.PCR04=").removesuffix(b";\n"))


def test_same_orders_and_failures_are_visible():
    assert (HERE / "records.js").read_bytes() == build()
    vault = archive()
    for variant, d in vault.items():
        assert len(d["rooms"]) == 11 and len(d["tools"]) == 8 and len(d["probes"]) == 32
        assert len(d["pairs"]) == 33 and len(d["sweep"]) == 122
        assert all(
            p["v3"] == p["v4"] and not p["checks"] and not p["differences"]
            for p in d["pairs"]
        )
        assert all(int(p["returns"]) == 11 for p in d["pairs"] if p["v4"] == "closed")
        assert all(
            r["operations"][-1]["reason"] == "unlocked"
            for r in d["probes"]
            if r["fault"] == "unlocked"
        )
        assert d["summary"]["control_errors"] == 0
        assert d["summary"]["witness_errors"] == 0
        with np.load(
            HERE / "validation" / variant / "tracks.npz", allow_pickle=False
        ) as raw:
            for key, blob in d["tracks"].items():
                assert (
                    gzip.decompress(b64decode(blob)) == raw[key].astype("<f4").tobytes()
                )
            for r in d["pull"]:
                f = raw[r["track"]]
                np.testing.assert_allclose(f, r["samples"], atol=1e-8)
                assert bool(f[-1, 2] > 0.15) == r["missing"]
                assert bool(f[:, 3:5].max() > 0.02) != r["missing"]
                if not r["missing"]:
                    assert f[:, 1].max() == 10 and abs(f[-1, 2]) < 0.01
    for a, b in zip(vault["round"]["sweep"], vault["back"]["sweep"], strict=True):
        for key in (
            "group",
            "seed",
            "kind",
            "zone",
            "fault",
            "open_N",
            "close_N",
            "v3",
        ):
            assert a[key] == b[key]
        if a["fault"] == "load":
            assert float(a["deflection_mm"]) > float(b["deflection_mm"]) > 0
    ref = json.loads(
        (HERE.parent / "v3" / "records.js")
        .read_bytes()
        .removeprefix(b"window.PCR03=")
        .removesuffix(b";\n")
    )
    for p, q in zip(ref["probes"], vault["back"]["probes"][:30], strict=True):
        assert all(
            p[k] == q[k] for k in ("kind", "zone", "fault", "loads", "seed", "params")
        )


def test_assembly_review():
    from scripts.pcr04_parts import PARTS, DEST, build as components
    from scripts.pcr04_review import gap_screen

    with PARTS.open() as f:
        parts = list(csv.DictReader(f))
    keys = {p["id"] for p in parts}
    assert len(keys) == len(parts) and all(
        p["status"] == "暂用" and all(p.values()) for p in parts
    )
    rows, solids = components()
    assert {r["part"] for r in rows} <= keys
    assert {r["part"] for r in rows if r["shape"].startswith("keeper")} == {"D04"}
    with (DEST / "mapping.csv").open() as f:
        assert list(csv.DictReader(f)) == rows
    assert json.loads((DEST / "shapes.json").read_bytes()) == solids
    review = json.loads((HERE / "mechanical-review.json").read_bytes())
    assert review["slots"] == list(gap_screen())
    assert len(review["slots"]) == 360
    assert all(r["v4_clear"] == (r["layout"] == "pitch") for r in review["slots"])
    for v in ("round", "back"):
        assert len(review[v]["foot_screen"]) == 6
        assert all(r["min_bound_mm"] > 0 for r in review[v]["foot_screen"])


@pytest.mark.parametrize(
    "scene,seed",
    [
        ("fabricated", 99),
        ("round/normal", False),
        ("back/lid", -1),
        ("back/cold", 1000000000),
        ("v3/normal", 1),
        ("round/invalid", 1),
        (None, 1),
    ],
)
def test_local_rejection(scene, seed):
    with pytest.raises(ValueError, match="scenario"):
        rerun(scene, seed)


def test_local_early_stop():
    d = json.loads(rerun("back/cold", 91703))
    assert not d["tracks"] and not d["models"]
    assert unpack(d["room"])["trial"]["status"] == "cold_unverified"


@pytest.mark.skipif(
    not shutil.which("node")
    or not (ROOT / "experiments/t03_water/node_modules/three").exists(),
    reason="requires offline viewer dependencies",
)
@pytest.mark.parametrize("variant", ["round", "back"])
def test_poses_match_solver_including_reversed_mount(variant):
    data = archive()[variant]
    samples, expected = [], []
    geometry = {key: unpack(v) for key, v in data["models"].items()}
    for r in [*data["probes"], *data["tools"]]:
        if "task" in r:
            m = tools(r["task"], variant)[0]
            ops = [r]
        else:
            p = r["params"]
            layout = r["fault"] if r["fault"] in ("tight", "narrow") else None
            m = cell_model(
                r["kind"],
                tuple(p["slot"]),
                tuple(p["xy"]),
                variant,
                layout,
                r["fault"] == "jam",
                r["fault"] == "unlocked",
            )
            ops = r["operations"]
        d = mj.MjData(m)
        for o in ops:
            frames = np.frombuffer(
                gzip.decompress(b64decode(data["tracks"][o["track"]])), "<f4"
            ).reshape(o["steps"] + 1, -1)
            peak = (
                int(np.argmax(frames[:, 30]))
                if "task" not in r
                else int(np.argmax(frames[:, -1]))
            )
            for f in frames[[0, len(frames) // 2, peak, -1]]:
                samples.append([o["model"], f.tolist()])
                d.qpos[:] = f[1 : m.nq + 1] if "task" in r else np.r_[f[1:16], f[25:27]]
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


def test_local_sources_and_replay_dependencies_resolve():
    import re
    from urllib.parse import urljoin, urlsplit
    from scripts.pcr04_live import Laboratory

    for name, pattern in [
        ("index.html", r'(?:href|src)="([^"]+)"'),
        ("README.md", r"\]\(([^)\n]+)\)"),
    ]:
        for ref in re.findall(pattern, (HERE / name).read_text()):
            if ref.startswith(("#", "data:", "http:", "https:")):
                continue
            assert urlsplit(urljoin(Laboratory.base, ref)).path in Laboratory.files
    assert all((ROOT / p[1:]).is_file() for p in Laboratory.files)
