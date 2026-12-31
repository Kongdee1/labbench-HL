"""Audit the published rigid opener and its offline replay without installing OCC."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "experiments/contact/v5"


def test_opener_release():
    data = json.loads((ROOT / "clearance.json").read_text())
    for name, digest in data["sources"].items():
        assert sha256((ROOT.parent / name).read_bytes()).hexdigest() == digest
    with ZipFile(ROOT / "labbench-v5-step.zip") as files:
        assert json.loads(files.read("clearance.json")) == data
        part = files.read("blade.step")
        assert (ROOT / "blade.step").read_bytes() == part
        assert sha256(part).hexdigest() == data["blade_sha256"]
        assert part.count(b"MANIFOLD_SOLID_BREP(") == 1
        rows = {a["name"]: a for a in data["assemblies"]}
        assert set(rows) == {"ep15", "ep20", "p96", "p384"}
        for name, row in rows.items():
            assert sha256(files.read(name + ".step")).hexdigest() == row["sha256"]
            assert not any(c["overlaps"] for c in row["keyframes"])
            assert min(row["min_mm"].values()) > 0
            assert 245 <= min(row["wrist_z_mm"]) <= max(row["wrist_z_mm"]) <= 445
            if name.startswith("ep"):
                assert row["nominal"] == 274 and row["tangent"] == 222
                assert row["offset_ear"] == dict(
                    separated=16, penetrating=16, tangent=28
                )
                assert all(q["overlap_mm3"] < 1e-5 for q in row["shell_discrepancies"])
        window = dict(rows["ep15"]["window_interference_deg_mm3"])
        assert min(window) == 37 and window[90] > 4


def test_clip_has_one_stationary_attachment_and_no_new_axis():
    page = (ROOT / "index.html").read_text()
    (models, _), _ = json.JSONDecoder().raw_decode(
        page.split("const [models,actions]=", 1)[1]
    )
    for name in ("ep15", "ep20", "p96", "p384"):
        model = models[name]
        parts = {p["id"]: p["g"] for p in model["parts"]}
        assert parts["blade"] == "carrier"
        assert "rocker" not in parts.values() and "rocker_motor" not in parts
        for closing, frames in enumerate(model["clips"]):
            for state, poses in frames:
                pose = poses["carrier"]
                assert pose == poses["finger"]
                assert pose[0:3] + pose[4:7] + pose[8:11] == [1, 0, 0, 0, 1, 0, 0, 0, 1]
            if name.startswith("ep"):
                assert len(frames) == 137
                assert frames[0][0]["approach"] == frames[-1][0]["approach"] == -8
                assert frames[0][0]["angle"] == 110 * closing
                assert frames[-1][0]["angle"] == 110 * (1 - closing)
                assert all(s["closing"] == bool(closing) for s, _ in frames)
