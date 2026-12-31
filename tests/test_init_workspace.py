from pathlib import Path

import pytest

from scripts.init_workspace import ROOT, initialize


def test_repeat_initialization_preserves_existing_runs(tmp_path):
    outputs = initialize(tmp_path)
    assert {p.name for p in outputs} == {
        "baseline",
        "development",
        "validation",
        "exports",
    }
    assert all(p.is_dir() and p.parent == tmp_path / "results" for p in outputs)
    record = tmp_path / "results/development/record.json"
    record.write_text("original")
    assert initialize(tmp_path) == outputs
    assert record.read_text() == "original"


def test_create_experiment_once(tmp_path):
    templates = tmp_path / "experiments/templates"
    templates.mkdir(parents=True)
    for name in ("PROTOCOL.md", "REPORT.md"):
        source = ROOT / "experiments/templates" / name
        (templates / name).write_bytes(source.read_bytes())
    path = initialize(tmp_path, "t01_validation/v2")[-1]
    assert path == tmp_path / "experiments/t01_validation/v2"
    for name in ("PROTOCOL.md", "README.md"):
        assert "t01_validation/v2" in (path / name).read_text()
    report = path / "README.md"
    report.write_text("original")
    with pytest.raises(FileExistsError):
        initialize(tmp_path, "t01_validation/v2")
    assert report.read_text() == "original"


@pytest.mark.parametrize(
    "group", ["../v2", "/tmp/v2", "a/..", "a/b/c", "templates/v1", ""]
)
def test_reject_invalid_paths(tmp_path: Path, group):
    with pytest.raises(ValueError):
        initialize(tmp_path, group)
    assert not list(tmp_path.iterdir())
