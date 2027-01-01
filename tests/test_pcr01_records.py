"""Check the published viewer against evidence rather than internal display states."""

from base64 import b64decode
import csv
from hashlib import sha256
import gzip
import io
import json
import numpy as np
from PIL import Image
import pytest
from experiments.pcr.v1 import study
from experiments.pcr.v1.ledger import ROOT
from scripts.build_pcr01 import build
from scripts.pcr01_live import rerun


def test_published_scenarios_and_actions():
    raw = (study.HERE / "records.js").read_bytes()
    assert build() == raw
    data = json.loads(raw.removeprefix(b"window.PCR01=").removesuffix(b";\n"))
    assert set(data["samples"]) == set(study.CASES)
    with (ROOT / "docs/capabilities/actions.csv").open() as f:
        capabilities = {r["id"] for r in csv.DictReader(f)}
    with (study.HERE / "actions.csv").open() as f:
        actions = list(csv.DictReader(f))
    assert {k for r in actions for k in r["capabilities"].split()} <= capabilities
    events = set()
    for scene, item in data["samples"].items():
        clip = json.loads(gzip.decompress(b64decode(item["blob"])))
        r = clip["trial"]
        events.update(e["event"] for e in r["events"])
        assert scene == r["scene"]
        assert sum(frame[0] for frame in clip["frames"]) == r["steps"]
        assert len(clip["photos"]) == sum(e["event"] == "scan" for e in r["events"])
        assert bool(r["image_sha"]) == bool(item["image"])
        if item["image"]:
            with Image.open(io.BytesIO(b64decode(item["image"]))) as img:
                assert sha256(np.asarray(img).tobytes()).hexdigest() == r["image_sha"]
    assert events == {k for r in actions for k in r["events"].split()}


def test_paired_recovery_and_no_inherited_receipt():
    with gzip.open(study.HERE / "validation/trials.jsonl.gz") as f:
        rows = [json.loads(line) for line in f]
    for seed in {r["seed"] for r in rows}:
        group = {r["scene"]: r for r in rows if r["seed"] == seed}
        assert set(group) == set(study.CASES)
        for key in ("run", "image_sha", "receipt", "tally", "gel"):
            assert group["normal"][key] == group["restart"][key]
        for name in set(group) - {"normal", "restart"}:
            assert group[name]["receipt"] is None
        assert group["weak_control"]["image_sha"] and not group["weak_control"]["gel"]
        assert not group["swap_lane"]["image_sha"]
        assert group["wrong_ack"]["gel"] and not group["wrong_ack"]["receipt"]


def test_local_simulation_restricts_input():
    for scene, seed in [
        ("normal", True),
        ("normal", -1),
        ("normal", 1e9),
        ("normal", 10**9),
        ("arbitrary", 0),
    ]:
        with pytest.raises(ValueError, match="scenario"):
            rerun(scene, seed)
