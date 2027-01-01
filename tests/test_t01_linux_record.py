"""The separate Linux record: same scenes, Linux sandbox, old records untouched."""

import json
import sys
from pathlib import Path

import pytest

from validation.t01_linux import freeze

linux = pytest.mark.skipif(sys.platform != "linux", reason="Linux record")
ROOT = Path(__file__).resolve().parents[1]
R5 = json.loads((ROOT / "validation" / "t01_r5" / "freeze.json").read_text())
PLAN = json.loads((ROOT / "validation" / "t01_linux" / "protocol.json").read_text())
R5_PLAN = json.loads((ROOT / "validation" / "t01_r5" / "protocol.json").read_text())


def test_the_scenes_are_the_r5_scenes():
    assert PLAN["seeds"] == R5_PLAN["seeds"]
    assert PLAN["arms"] == R5_PLAN["arms"]
    assert PLAN["based_on"] == "validation/t01_r5"
    assert PLAN["track"] != R5_PLAN["track"]


def test_the_record_pins_the_macos_pair_unchanged_and_the_linux_sandbox():
    pinned = freeze.infrastructure(R5)
    for path, digest in R5["infrastructure_sha256"].items():
        assert pinned[path] == digest, path
    for path in freeze.SANDBOX:
        assert path in pinned
        assert len(pinned[path]) == 64


def test_no_record_is_committed_because_it_must_be_made_on_the_host():
    assert not (ROOT / "validation" / "t01_linux" / "freeze.json").exists()


@linux
def test_a_generated_record_passes_its_own_checks():
    from validation.t01_linux import run

    record = freeze.record()
    assert record["sandbox"] == "linux"
    assert record["based_on"] == "validation/t01_r5/freeze.json"
    for key in ("policy", "policy_sha256", "policy_bytes", "source_commit"):
        assert record[key] == R5[key]
    assert run.frozen(record).sha256 == R5["policy_sha256"]


@linux
def test_a_tampered_record_is_refused():
    from validation.t01_linux import run

    record = freeze.record()
    record["infrastructure_sha256"]["benchmark/sandbox_linux.py"] = "0" * 64
    with pytest.raises(ValueError, match="Changed infrastructure"):
        run.frozen(record)
    record = freeze.record()
    record["sandbox"] = "darwin"
    with pytest.raises(ValueError, match="Wrong scorer or sandbox"):
        run.frozen(record)


def test_freezing_elsewhere_is_refused(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    with pytest.raises(RuntimeError, match="Linux host"):
        freeze.record()


def test_running_elsewhere_is_refused(monkeypatch, tmp_path):
    from validation.t01_linux import run

    monkeypatch.setattr(sys, "platform", "darwin")
    with pytest.raises(RuntimeError, match="Linux sandbox"):
        run.run(tmp_path / "run")
