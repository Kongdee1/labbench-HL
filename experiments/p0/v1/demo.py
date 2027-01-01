"""Run one dry order without writing into the sealed validation archive."""

import argparse
import json
from . import bench, validate, orders
from .review import check_order


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--part", choices=bench.NAMES, default="ep15")
    p.add_argument("--fault", choices=bench.FAULTS, default="normal")
    p.add_argument("--start", choices=("A", "B"), default="A")
    p.add_argument(
        "--mode", choices=("nominal", "vision", "mechanical"), default="nominal"
    )
    p.add_argument("--seed", type=int, default=861)
    args = p.parse_args()
    if not 1 <= args.seed <= 1_000_000:
        p.error("Use a development seed between 1 and 1000000")
    name = "/".join((args.part, args.mode, args.start))
    kind = "blocked" if args.fault in orders.BLOCK else "chain"
    row = bench.job((kind, args.seed, args.fault, name, validate.VERSIONS))
    check_order(row)
    print(
        json.dumps(
            dict(stage="demo", start=args.start, mode=args.mode, **row),
            indent=2,
            allow_nan=False,
            default=lambda v: v.item(),
        )
    )


if __name__ == "__main__":
    main()
