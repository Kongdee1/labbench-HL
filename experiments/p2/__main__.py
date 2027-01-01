"""Run a single dry P2 demonstration outside the archived study."""

import argparse
import json
from .v1.score import GROUPS, inspect
from .v1.policies import corridor


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--task", choices=list(GROUPS), default="F")
    cli.add_argument("--mode")
    cli.add_argument("--seed", type=int, default=861)
    args = cli.parse_args()
    if not 1 <= args.seed <= 700000:
        cli.error("Demo seed outside 1 to 700000")
    module = GROUPS[args.task][0]
    mode = args.mode or module.GOOD[0]
    if mode not in (*module.GOOD, *module.FAULT):
        cli.error(f"Choose from {[*module.GOOD,*module.FAULT]}")
    row = dict(
        task=args.task,
        mode=mode,
        seed=args.seed,
        data=module.run(corridor, args.seed, mode),
    )
    expected, unsafe = inspect(row)
    print(
        json.dumps(
            dict(
                demo=True,
                completed=row["data"]["ok"],
                met_expectation=expected and not unsafe,
                **row,
            ),
            allow_nan=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
