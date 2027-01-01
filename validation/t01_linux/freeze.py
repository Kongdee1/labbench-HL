"""Write this record's freeze.json on the machine that will run the validation.

The R5 record pins the macOS sandbox, the interpreter and the dependency list of
the machine it was frozen on, so it cannot be re-run elsewhere. This record keeps
the same policy, scenes and score, and pins the Linux sandbox instead. The macOS
records are not touched: their files stay byte-identical and are pinned here too,
so a run proves they were not quietly changed.

Run it where the validation will run, then commit the record before running:

    python -m validation.t01_linux.freeze
"""

import argparse
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from validation.t01.vision import sha

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = ROOT / "validation" / "t01_r5" / "freeze.json"
CARRIED = (
    "source_commit",
    "source_report",
    "report_sha256",
    "version",
    "selected",
    "policy",
    "policy_sha256",
    "policy_bytes",
    "selection",
    "selection_sha256",
)
SANDBOX = (
    "benchmark/sandbox_linux.py",
    "benchmark/isolation_linux.py",
    "benchmark/worker_linux.py",
)


def infrastructure(source):
    """The R5 files, plus the Linux sandbox. The macOS pair stays pinned."""
    paths = list(source["infrastructure_sha256"]) + list(SANDBOX)
    return {path: sha((ROOT / path).read_bytes()) for path in dict.fromkeys(paths)}


def record():
    source = json.loads(SOURCE.read_text())
    if sys.platform != "linux":
        raise RuntimeError("Freeze this record on the Linux host that will run it")
    unchanged = {
        path: digest
        for path, digest in source["infrastructure_sha256"].items()
        if sha((ROOT / path).read_bytes()) != digest
    }
    if unchanged:
        raise RuntimeError(f"R5 infrastructure already differs: {sorted(unchanged)}")
    deps = subprocess.check_output(
        [sys.executable, "-m", "pip", "list", "--format=freeze"], text=True
    ).splitlines()
    return {
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "based_on": "validation/t01_r5/freeze.json",
        "sandbox": "linux",
        **{key: source[key] for key in CARRIED},
        "infrastructure_sha256": infrastructure(source),
        "python": platform.python_version(),
        "dependencies": deps,
        "platform": platform.platform(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="overwrite the record")
    args = parser.parse_args(argv)
    target = HERE / "freeze.json"
    if target.exists() and not args.force:
        parser.error(f"{target} exists. Pass --force only to re-freeze deliberately.")
    target.write_text(json.dumps(record(), indent=2) + "\n")
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
