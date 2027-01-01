"""Post-freeze evidence. Include negative controls and compare actual case identities."""

from base64 import b64decode
import csv
import gzip
import json
from pathlib import Path
import re
import numpy as np
import pytest
from experiments.pcr.v6.model import HERE, DRIVE
from experiments.pcr.v6.study import c3, LOCK, START, root, unpack
from scripts import build_pcr06 as browser
from scripts.pcr06_live import rerun, configure, Laboratory
from scripts.pcr06_response import FIELDS, compare
from scripts.pcr06_review import summary

ROOT = HERE.parents[2]


def test_frozen_model_and_comparisons():
    lock = c3.load(LOCK)
    assert lock["policy"] == c3.sha(c3.wire(lock["files"]))
    assert c3.load(START)["freeze"] == c3.sha(LOCK.read_bytes())
    for f, digest in lock["files"].items():
        assert c3.sha((ROOT / f).read_bytes()) == digest
    result = summary(True)
    for phase in ("public", "independent"):
        back = result[phase]["back"]
        assert not back["failures"]
        assert back["corners"]["joint"] == 128 and back["all_checks"] == 236
        assert back["accepted"]["joint"] == 182 and back["controls"] == {
            "n": 54,
            "correct": 54,
        }
        assert back["repeat"] == {"ep15": 24, "pcr200": 24}
        assert result[phase]["round"]["failures"]["probes"] == 3
        for v in ("back", "round"):
            p = root(phase, v)
            rows = unpack(p / "probes/records.jsonl.gz")
            jam = [r["operations"] for r in rows if r["fault"] == "jam"]
            assert len(jam) == 6 and all(
                len(u) == 1
                and u[0]["unexpected"] == "railStop/spine"
                and u[0]["reason"] == "interference"
                for u in jam
            )
            assert all(
                r["operations"][-1]["guard"]["verdict"] == "encoder"
                for r in rows
                if r["fault"] == "miss"
            )
            if phase == "public":
                with (p / "comparison.csv").open() as stream:
                    pairs = list(csv.DictReader(stream))
                assert len(pairs) == 33 and all(
                    not x["differences"] and not x["checks"] for x in pairs
                )
    assert result["independent"]["back"]["aging"] == {"ep15": 48, "pcr200": 48}
    assert result["independent"]["back"]["shift"] == dict(datum=24, encoder=2, ok=4)


def test_libraries_and_viewer_paths():
    locked = (ROOT / "library/parts/pcr-v6.csv").read_bytes()
    assert (ROOT / "library/parts/pcr-v6-register.csv").read_bytes() == locked.replace(
        "D06,自定义,导轨,被动基准标记".encode(), "D08,自定义,导轨,被动基准标记".encode()
    )
    with (ROOT / "library/parts/pcr-v6-register.csv").open() as f:
        parts = list(csv.DictReader(f))
    assert len({p["id"] for p in parts}) == len(parts) == 38
    assert all(p["status"] == "暂用" and None not in p for p in parts)
    for item in c3.load(ROOT / "library/review-pcr-v6.json")["review"]:
        assert set(item["parts"]) <= {p["id"] for p in parts}
        for k in ("source", "evidence"):
            assert (ROOT / "library" / item[k]).is_file()
    configure()
    for url in re.findall(
        r'(?:href|src)="([^"#]+)"', (HERE / "index.html").read_text()
    ):
        if url.startswith("data:"):
            continue
        p = (HERE / url).resolve()
        assert p.is_file() and "/" + str(p.relative_to(ROOT)) in Laboratory.files


def test_offline_playback_is_lossless_and_indexed():
    for name, data in browser.build():
        assert (HERE / name).read_bytes() == data and len(data) < 50 * 1024**2
        catalog = json.loads(data.split(b"=", 1)[1][:-2])
        if name == "records.js":
            entries = catalog["items"]
            assert len(entries) == len({r["id"] for r in entries}) == 2390
            continue
        assert set(catalog["cases"]) == {
            x["id"] for x in entries if x["offline"] and x["v"] == Path(name).stem
        }
        for k, raw in catalog["tracks"].items():
            assert c3.sha(gzip.decompress(b64decode(raw))) == k
        for item in catalog["cases"].values():
            r = (
                item["trial"]
                or json.loads(gzip.decompress(b64decode(item["room"])))["trial"]
            )
            if "stop" in r:
                assert not r["operations"] and len(r["parked"]) == 54
                model = catalog["models"][r["snapshot"]]
                assert {
                    b["name"]
                    for b in model["bodies"]
                    if b["joints"] and b["joints"][0][1] == 50
                } == {"carriage_base", "datum"}
            for o in r["operations"]:
                assert (
                    o["track"] in catalog["tracks"] and o["model"] in catalog["models"]
                )


def test_offline_response_reader_flags_limit_and_missing_channels(tmp_path):
    p = tmp_path / "synthetic.csv"
    for limit in (0, 1):
        with p.open("w", newline="") as out:
            w = csv.writer(out)
            w.writerow(FIELDS)
            for hz in DRIVE["sine_hz"]:
                phase = np.linspace(0, 6 * np.pi, 151)
                for a in phase:
                    w.writerow(
                        [
                            "z",
                            hz,
                            a / (2 * np.pi * hz),
                            np.sin(a),
                            np.sin(a - 0.15) / np.hypot(1, hz / 40),
                            limit,
                        ]
                    )
        result = compare(p, "back")
        assert result["diagnostic_only"] and len(result["missing"]) == 4
        z = result["axes"]["z"]
        assert bool(z["model_residuals"]) == bool(not limit)
        if limit:
            assert z["bandwidth_hz"] is None
        else:
            assert 39 < z["bandwidth_hz"] < 41
    p.write_text("axis,frequency_hz\n")
    with pytest.raises(ValueError):
        compare(p, "back")


def test_offline_rerun_restricts_inputs_and_keeps_stop():
    for key, seed in [
        ("back/ep15/0/120/0/fixed", True),
        ("back/ep15/0/0/0/slip", 7),
        ("a/ep15/0/40/5/miss", 1),
        ("bad", -1),
    ]:
        with pytest.raises(ValueError):
            rerun(key, seed)
    sample = json.loads(rerun("back/pcr200/0/120/60/fixed", 97100))
    assert sample["trial"]["stop"]["reason"] == "wear" and not sample["tracks"]
