"""Generate replay traces for an explicitly identified development seed."""

import argparse
import hashlib
import json
import platform
from pathlib import Path
from importlib.metadata import version

from labbench import gravimetry, water_station as ws

HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=42)
    seed = p.parse_args().seed
    runs = [ws.Station(name, seed).run() for name in ws.SCENARIOS]
    out = HERE / "traces.json"
    out.write_text(json.dumps(runs, separators=(",", ":"), allow_nan=False))
    record = dict(
        seed=seed,
        track="T03 water engineering demo",
        python=platform.python_version(),
        mujoco=version("mujoco"),
        policy="fixed feedback v1, no learning",
        hashes={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(ws.__file__), Path(gravimetry.__file__), out]
        },
        summary=[
            {**{k: v for k, v in r.items() if k != "frames"}, "end": r["frames"][-1]}
            for r in runs
        ],
    )
    (HERE / "record.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
