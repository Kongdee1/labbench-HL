"""Reproduce the public development suite into a new results directory."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp
from .cell import HERE, ROOT, check


def main():
    check()
    output = Path(mkdtemp(prefix="bench-v1-", dir=ROOT / "results"))
    print(output, flush=True)
    changed = []
    for module, filename in (
        ("run", "development.json"),
        ("stations", "stations.json"),
    ):
        with (output / filename).open("x") as f:
            subprocess.run(
                [sys.executable, "-m", f"{__package__}.{module}"],
                stdout=f,
                cwd=ROOT,
                check=True,
            )
        old = json.loads((HERE / filename).read_text())
        new = json.loads((output / filename).read_text())
        for key in sorted((old.keys() | new.keys()) - {"commit"}):
            if old.get(key) != new.get(key):
                changed.append(f"{filename}/{key}")
    if changed:
        raise SystemExit("Review differences: " + ", ".join(changed))
    print("Development records match, excluding commit IDs.")


if __name__ == "__main__":
    main()
