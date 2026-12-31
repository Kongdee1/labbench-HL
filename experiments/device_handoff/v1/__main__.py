"""Run a digital reference order or the 24-case matrix with no external connections."""

import argparse
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from ...capabilities.v3.channel import channel
from ...capabilities.v3.run import frozen, document
from .ports import connected, Store
from .study import execute, matrix
from .workflow import TARGETS, FAULTS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=62000)
    parser.add_argument("--target", type=int, choices=TARGETS)
    parser.add_argument("--multiplier", type=int, choices=(1, 2))
    parser.add_argument("--fault", choices=FAULTS)
    parser.add_argument("--matrix", action="store_true")
    parser.add_argument(
        "--output", type=Path, help="new directory for SQLite and full per-order traces"
    )
    args = parser.parse_args()
    case = {
        k: v
        for k, v in vars(args).items()
        if k in ("target", "multiplier", "fault") and v is not None
    }
    if args.matrix and case:
        parser.error("matrix supplies all profiles")
    cases = matrix(args.seed) if args.matrix else [dict(seed=args.seed, **case)]
    with ExitStack() as stack:
        if args.output:
            args.output.mkdir(parents=True, exist_ok=False)
            folder = args.output
        else:
            folder = Path(stack.enter_context(TemporaryDirectory()))
        port = stack.enter_context(connected(folder))
        step = stack.enter_context(channel(frozen()))
        store = Store(folder)
        passed = True
        for settings in cases:
            run, row, result = execute(step, port, store, settings)
            if args.output:
                result["traces"] = {k: b.trace for k, b in run.benches.items()}
                (folder / (row["order"] + ".json")).write_bytes(document(result))
            print(
                row["order"],
                row["target"],
                row["multiplier"],
                row["fault"] or "regular",
                row["stop"] or "closed",
                "PASS" if row["ok"] else row["issues"],
            )
            if not args.matrix:
                print(document(row).decode())
            passed &= row["ok"]
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
