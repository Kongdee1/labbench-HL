"""Simulate one complete work order under the DIY study profile."""

import argparse
import json
from . import run
from ..v1 import orders


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part", choices=run.b.NAMES, default="ep15")
    parser.add_argument("--fault", choices=run.b.FAULTS, default="normal")
    parser.add_argument("--seed", type=int, default=861)
    parser.add_argument(
        "--mode", choices=("nominal", "vision", "mechanical"), default="nominal"
    )
    parser.add_argument("--start", choices=("A", "B"), default="A")
    args = parser.parse_args()
    if not 1 <= args.seed <= 1_000_000:
        parser.error("development seeds 1 to 1000000 only")
    kind = "blocked" if args.fault in orders.BLOCK else "chain"
    name = "/".join([args.part, args.mode, args.start])
    row = run.job((kind, args.seed, args.fault, name, run.VERSIONS))
    run.review.check_order(row)
    print(
        json.dumps(
            dict(
                profile=run.SPEC["name"],
                mode=args.mode,
                start=args.start,
                stage="demo",
                **row,
            ),
            allow_nan=False,
            default=lambda v: v.item(),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
