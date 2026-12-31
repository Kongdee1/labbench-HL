"""Run the M1 engineering checks and emit a JSON record. No policy evaluation."""

import hashlib
import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from labbench.api import Action
from labbench.sim import Workcell

ROOT = Path(__file__).resolve().parents[1]


def command(*args):
    return subprocess.check_output(args, text=True, cwd=ROOT).strip()


def main():
    start = time.monotonic()
    record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "track": "development/infrastructure",
        "hypothesis": "Both free bodies fall under gravity and settle on the deck.",
        "policy": None,
        "policy_sha256": None,
        "commit": command("git", "rev-parse", "HEAD"),
        "dirty": bool(command("git", "status", "--porcelain")),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "dependencies": command(
            sys.executable, "-m", "pip", "list", "--format=freeze"
        ).splitlines(),
        "files_sha256": {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in ("labbench/development.toml", "labbench/workcell.xml")
        },
        "budget": "25 hold steps per public seed, no policy search",
        "changes": "Initial M1 physics validation",
        "limitations": "No sorting score or hardware execution",
        "drops_mm": {},
        "failures": [],
    }
    with Workcell(rgb=False) as cell:
        for seed in (0, 17, 42, 101):
            cell.reset(seed=seed)
            before = cell.oracle().objects
            for _ in range(25):
                cell.step(Action())
            drops = {
                name: (before[name].xyz_m[2] - pose.xyz_m[2]) * 1000
                for name, pose in cell.oracle().objects.items()
            }
            record["drops_mm"][seed] = drops
            if any(not abs(d - 12) <= 0.2 for d in drops.values()):
                record["failures"].append(seed)
    record["elapsed_s"] = time.monotonic() - start
    print(json.dumps(record, indent=2))
    return int(bool(record["failures"]))


if __name__ == "__main__":
    sys.exit(main())
