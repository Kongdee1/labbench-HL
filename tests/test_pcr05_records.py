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

from experiments.pcr.v5.model import HERE, ROOT, cell_model, Fit
from experiments.pcr.v5.utility import tools
from scripts.build_pcr05 import build
from scripts.pcr05_live import rerun


def unpack(s):
    return json.loads(gzip.decompress(b64decode(s)))


def archive():
    raw = (HERE / "records.js").read_bytes()
    vault = json.loads(raw.removeprefix(b"window.PCR05=").removesuffix(b";\n"))
    for v, d in vault.items():
        extra = (HERE / ("sweep-" + v + ".js")).read_bytes()
        prefix = f"Object.assign(window.PCR05.{v}.tracks,".encode()
        chunk = json.loads(extra.removeprefix(prefix).removesuffix(b");\n"))
        assert not chunk.keys() & d["tracks"].keys()
        d["tracks"].update(chunk)
    return vault


def test_same_orders_and_failures_are_visible():
    for name, content in build():
        assert (HERE / name).read_bytes() == content
    vault = archive()
    for variant, d in vault.items():
        assert (
            len(d["rooms"]) == 11
            and len(d["tools"]) == 8
            and len(d["probes"]) == (164 if variant == "back" else 152)
        )
        assert len(d["pairs"]) == 33 and len(d["sweep"]) == 236
        assert all(
            p["v4"] == p["v5"] and not p["checks"] and not p["differences"]
            for p in d["pairs"]
        )
        assert all(int(p["returns"]) == 11 for p in d["pairs"] if p["v5"] == "closed")
        assert all(
            r["operations"][-1]["reason"] == "unlocked"
            for r in d["probes"]
            if r["fault"] == "unlocked"
        )
        assert d["summary"]["utility"] == {"ok": 24}
        assert d["summary"]["outages"] == 4
        assert d["summary"]["repeat_cycles"] == (24 if variant == "back" else 18)
        assert d["summary"]["repeat_returns"] == 0
        assert sum(r["reason"] == "interference" for r in d["repeat"]) == 2
        assert sum(int(r["matched_tracks"]) for r in d["witness"]) == 180
        assert len(d["witness"]) == 30
        assert d["summary"]["control_errors"] == 0
        assert d["summary"]["witness_errors"] == 0
        with (
            np.load(
                HERE / "validation" / variant / "tracks.npz", allow_pickle=False
            ) as raw,
            np.load(HERE / "supplement" / "tracks.npz", allow_pickle=False) as other,
            np.load(HERE / "combined" / "tracks.npz", allow_pickle=False) as joint,
            np.load(HERE / "encoder" / "tracks.npz", allow_pickle=False) as encoder,
        ):
            for key, blob in d["tracks"].items():
                bank = next(b for b in (raw, other, joint, encoder) if key in b)
                assert (
                    gzip.decompress(b64decode(blob))
                    == bank[key].astype("<f4").tobytes()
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
            "v4",
            "fit",
            "delay_ms",
        ):
            assert a[key] == b[key]
        if a["fault"] == "load":
            assert float(a["deflection_mm"]) > float(b["deflection_mm"]) > 0
    ref = json.loads(
        (HERE.parent / "v4" / "records.js")
        .read_bytes()
        .removeprefix(b"window.PCR04=")
        .removesuffix(b";\n")
    )
    for v, d in vault.items():
        for p, q in zip(ref[v]["probes"], d["probes"][:32], strict=True):
            assert all(
                p[k] == q[k]
                for k in ("kind", "zone", "fault", "loads", "seed", "params")
            )
        assert {r["fit_name"] for r in d["probes"]} == {
            "nominal",
            "tight",
            "loose",
            "mixed",
            "bind",
            "matched",
            "original",
            "advance",
        }
        assert {r["delay_ms"] for r in d["probes"]} == {0, 0.5, 1, 2, 4}
        for r in d["probes"]:
            if r["group"] == "outage":
                op = r["operations"][-1]
                assert op["reason"] == "stale" and op["op"] == "close"
                assert op["snap_tick"] is None and op["trigger_tick"] is None
                assert op["phases"][-1][1] == "press"
            for o in r["operations"]:
                t = np.frombuffer(
                    gzip.decompress(b64decode(d["tracks"][o["track"]])), "<f4"
                ).reshape(o["steps"] + 1, 38)
                valid = t[:, 33] >= 0
                if r["fault"] != "loss":
                    assert (t[valid, 34] - t[valid, 33] == r["delay_ms"] * 16).all()
                if o["trigger_tick"] is not None:
                    assert o["trigger_tick"] - o["reading_tick"] >= o["delay_ms"] * 16


def test_assembly_review():
    from scripts.pcr05_parts import PARTS, DEST, build as components
    from scripts.pcr05_review import report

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
    assert json.loads(json.dumps(report())) == review
    assert len(review["slots"]) == 360
    assert all(r["v5_clear"] == (r["layout"] == "pitch") for r in review["slots"])
    assert {r["part"] for r in rows if r["shape"].startswith("foot")} == {"D05"}
    conflicts = json.loads((ROOT / "library/review-pcr-v5.json").read_bytes())
    assert conflicts["status"] == "provisional"
    assert all(set(r["parts"]) <= keys for r in conflicts["review"])
    for item in conflicts["review"]:
        for k in ("source", "evidence"):
            assert (ROOT / "library" / item[k]).is_file()
    for v in ("back", "round"):
        r = review[v]
        assert r["paired_tracks"] == 180 and r["archived_outcome_changes"] == 0
        assert r["v5_paired"]["motion"] == 30
        assert r["extra"]["n"] == 110
        assert r["tools"]["motion"] == 24
        assert all(not c["complete"] for c in r["repeats"].values())
    assert review["back"]["v5_paired"]["joint"] == 30
    assert (
        review["back"]["v5_paired"]["peak_MPa"]
        < review["back"]["v4_conditional"]["peak_MPa"]
    )
    assert review["round"]["v5_paired"]["joint"] < 30
    assert review["round"]["v5_paired"]["yield_ok"] < 30


@pytest.mark.parametrize(
    "scene,seed",
    [
        ("fabricated", 99),
        ("round/normal", False),
        ("back/lid", -1),
        ("back/cold", 1000000000),
        ("v4/normal", 1),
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
    for r in [
        *data["probes"][:32],
        *data["probes"][32:-4:7],
        *data["probes"][-10:],
        *data["tools"],
    ]:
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
                Fit(**r["fit"]),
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
    from scripts.pcr05_live import Laboratory

    for name, pattern in [
        ("index.html", r'(?:href|src)="([^"]+)"'),
        ("README.md", r"\]\(([^)\n]+)\)"),
    ]:
        for ref in re.findall(pattern, (HERE / name).read_text()):
            if ref.startswith(("#", "data:", "http:", "https:")):
                continue
            assert urlsplit(urljoin(Laboratory.base, ref)).path in Laboratory.files
    assert all((ROOT / p[1:]).is_file() for p in Laboratory.files)


def test_full_high_load_corner_coverage_and_nominal_edge_matches():
    from dataclasses import asdict
    from experiments.pcr.v5.model import SPEC, fit_for
    from experiments.pcr.v5.strength import margins
    from scripts.pcr05_corners import DEST

    with DEST.open() as f:
        cases = list(csv.DictReader(f))
    for v in ["round", "back"]:
        with (HERE / "validation" / v / "probes.csv").open() as f:
            limits = [
                r
                for r in csv.DictReader(f)
                if r["group"] == "limits"
                and r["open_N"] == "13"
                and r["fit"] != "nominal"
            ]
        shared = 0
        for kind in ["ep15", "pcr200"]:
            for delay in [1, 2]:
                group = [
                    r
                    for r in cases
                    if r["variant"] == v
                    and r["kind"] == kind
                    and float(r["delay_ms"]) == delay
                ]
                configs = set()
                for r in group:
                    values = {key: float(r[key + "_mm"]) for key in SPEC["bounds_mm"]}
                    assert {key: abs(x) for key, x in values.items()} == SPEC[
                        "bounds_mm"
                    ]
                    configs.add(tuple(values.values()))
                    assert r["open_N"] == "13" and r["close_N"] == "67"
                    assert len(r["tracks_sha256"]) == 64
                    for key, x in margins(float(r["stress_MPa"])).items():
                        assert r[key] == ("" if x is None else str(x))
                    for ref in limits:
                        if (
                            ref["kind"] != kind
                            or float(ref["delay_ms"]) != delay
                            or values != asdict(fit_for(ref["fit"]))
                        ):
                            continue
                        shared += 1
                        assert r["reason"] == ref["v5"]
                        for key in (
                            "keeper_N",
                            "reaction_N",
                            "stress_MPa",
                            "travel_mm",
                            "deflection_mm",
                        ):
                            assert r[key] == ref[key]
                assert len(group) == len(configs) == 32
        assert shared == 8
    assert len(cases) == 256


def test_supplement_separates_endurance_and_guide_interventions():
    from hashlib import sha256
    from scripts.pcr05_recheck import DEST

    meta = json.loads((DEST / "report.json").read_bytes())
    assert (
        meta["freeze"]
        == json.loads((HERE / "validation/start.json").read_bytes())["freeze"]
    )
    assert (
        meta["code"]
        == sha256((ROOT / "scripts/pcr05_recheck.py").read_bytes()).hexdigest()
    )
    for name, h in meta["files"].items():
        assert sha256((DEST / name).read_bytes()).hexdigest() == h
    with (DEST / "cases.csv").open() as f:
        cases = list(csv.DictReader(f))
    assert len(cases) == 108
    with (DEST / "cycles.csv").open() as f:
        cycles = list(csv.DictReader(f))
    with (HERE / "assembly-corners.csv").open() as f:
        nominal = list(csv.DictReader(f))
    for v in ("back", "round"):
        group = [r for r in cases if r["variant"] == v]
        with (HERE / "validation" / v / "repeat.csv").open() as f:
            baseline = list(csv.DictReader(f))
        replay = [r for r in cycles if r["mode"] == "original" and r["variant"] == v]
        for a, b in zip(baseline, replay, strict=True):
            assert all(
                a[k] == b[k] for k in ("kind", "op", "reason", "tool_N", "stress_MPa")
            )
        skipped = [r for r in group if r["mode"] == "bind"]
        assert (
            len(skipped) == 1
            and skipped[0]["reason"] == "grip"
            and skipped[0]["checks"] == "diagnosis"
        )
        assert any(r["tracks_sha256"] == skipped[0]["tracks_sha256"] for r in nominal)
        paired = next(r for r in group if r["mode"] == "matched")
        assert all(
            paired[k] == skipped[0][k]
            for k in (
                "kind",
                "seed",
                "delay_ms",
                "radius_mm",
                "roof_mm",
                "rail_mm",
                "shoulder_mm",
                "xy_y_mm",
                "offset_y_mm",
            )
        )
        assert float(paired["channel_mm"]) == 0.010 and paired["reason"] == "ok"
        assert any(
            r["mode"] == "sorted" and r["tracks_sha256"] == paired["tracks_sha256"]
            for r in group
        )
        assert len([r for r in group if r["mode"] == "sorted"]) == 32
        assert len([r for r in group if r["mode"] == "edge"]) == 16
    with (
        np.load(DEST / "tracks.npz", allow_pickle=False) as bank,
        gzip.open(DEST / "trials.jsonl.gz") as f,
    ):
        for r in map(json.loads, f):
            previous = None
            digest = sha256()
            for o in r["operations"]:
                t = bank[o["track"]]
                assert sha256(t.tobytes()).hexdigest() == o["track"]
                digest.update(t.tobytes())
                if previous is not None:
                    np.testing.assert_array_equal(previous[1:16], t[0, 1:16])
                    np.testing.assert_array_equal(previous[25:27], t[0, 25:27])
                previous = t[-1]
            assert any(c["tracks_sha256"] == digest.hexdigest() for c in cases)
            if r["group"] == "advance" and r["variant"] == "back":
                assert [o["op"] for o in r["operations"]] == ["place"] + [
                    "open",
                    "close",
                ] * 24 + ["return"]
                assert all(
                    o["reason"] == "ok" and o["fatigue_ok"] and o["strength_ok"]
                    for o in r["operations"]
                )
