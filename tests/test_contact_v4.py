import csv
import hashlib
import json
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[1] / "experiments/contact/v4"


def test_design_input_and_step_integrity():
    manifest = json.loads((ROOT / "clearance.json").read_text())
    for name, digest in manifest["hashes"].items():
        assert hashlib.sha256((ROOT.parent / name).read_bytes()).hexdigest() == digest
    with zipfile.ZipFile(ROOT / "labbench-v4-step.zip") as f:
        assert json.loads(f.read("clearance.json")) == manifest
        assemblies = manifest["assemblies"]
        assert {r["name"] for r in assemblies} == {
            "ep15",
            "ep20",
            "c15",
            "c50",
            "p96",
            "p384",
        }
        for r in assemblies:
            blob = f.read(r["name"] + ".step")
            assert blob.startswith(b"ISO-10303-21;")
            assert hashlib.sha256(blob).hexdigest() == r["step_sha256"]
            assert min(r["minimum_mm"].values()) > 0
            assert all(not x["overlaps"] for x in r["keyframes"])
            assert r["wrist_z_mm"][0] >= 245 and r["wrist_z_mm"][1] <= 445
        assert sum(r["sampled_poses"] for r in assemblies) == 634


def test_action_catalog_distinguishes_preview_from_hardware():
    with (ROOT / "actions.csv").open() as f:
        actions = list(csv.DictReader(f))
    status = {r["id"]: r["当前证据"] for r in actions}
    assert len(status) == len(actions) == 35
    assert all(
        status[k] == "几何预览"
        for k in ["flip_open", "flip_close", "unscrew", "screw_on"]
    )
    assert all(
        status[k] == "接口预留" for k in ["thread_find", "torque_verify", "flip_verify"]
    )
    assert all(r["接触位置"] and r["完成判据或依赖"] for r in actions)
