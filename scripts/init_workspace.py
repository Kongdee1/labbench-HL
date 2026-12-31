"""Prepare local output directories and optionally start a versioned experiment."""

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ("baseline", "development", "validation", "exports")


def initialize(root: Path, experiment: str | None = None) -> list[Path]:
    """Create missing output parents only. Experiment directories must be new."""
    results = root / "results"
    outputs = [results / name for name in OUTPUTS]
    archive = root / "experiments"
    if experiment is not None:
        if not re.fullmatch(r"[a-z][a-z0-9_-]*/[a-z0-9][a-z0-9_.-]*", experiment):
            raise ValueError(
                "Expected a lowercase group/version, e.g. t01_validation/v2"
            )
        target = archive / experiment
        if target.parent == archive / "templates" or target.parent.is_symlink():
            raise ValueError("Choose a regular experiment group")
        if target.exists() or target.is_symlink():
            raise FileExistsError(f"Refusing to overwrite {target}")
        templates = archive / "templates"
        protocol = (templates / "PROTOCOL.md").read_text(encoding="utf-8")
        report = (templates / "REPORT.md").read_text(encoding="utf-8")

    for path in outputs:
        path.mkdir(parents=True, exist_ok=True)
    if experiment is not None:
        target.mkdir(parents=True, exist_ok=False)
        for name, text in (("PROTOCOL.md", protocol), ("README.md", report)):
            with (target / name).open("x", encoding="utf-8") as stream:
                stream.write(text.replace("{{experiment}}", experiment))
        return [*outputs, target]
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", metavar="GROUP/VERSION")
    args = parser.parse_args()
    try:
        for directory in initialize(ROOT, args.experiment):
            print(directory.relative_to(ROOT))
    except (ValueError, OSError) as error:
        parser.error(str(error))
