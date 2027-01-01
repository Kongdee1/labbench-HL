"""Simulate one dry P1 order outside the archived development and validation draws."""

import argparse
import json
from .v1 import flow, run

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("--fault", choices=["normal", *flow.ORDERS], default="normal")
cli.add_argument("--seed", type=int, default=861)
args = cli.parse_args()
if not 1 <= args.seed <= 700000:
    cli.error("Use demo seeds 1 to 700000")
row = run.work(("F", args.fault, args.seed, "adaptive"))
print(
    json.dumps(
        dict(profile="diy-v1", demo=True, **row),
        allow_nan=False,
        default=lambda x: x.item(),
        indent=2,
    )
)
