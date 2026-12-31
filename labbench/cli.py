"""Launch the workcell or capture a development frame."""

import argparse
from pathlib import Path

from PIL import Image

from .api import Action
from .sim import Workcell


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--snapshot", type=Path, help="save an RGB PNG after 0.5 simulated seconds"
    )
    mode.add_argument(
        "--frames", type=int, help="exit the interactive viewer after N frames"
    )
    args = parser.parse_args()
    if args.seed < 0 or (args.frames is not None and args.frames < 1):
        parser.error("seed must be non-negative and frames must be positive")
    if args.snapshot:
        with Workcell(rgb=False) as env:
            env.reset(seed=args.seed)
            for _ in range(25):
                env.step(Action())
            args.snapshot.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(env.render()).save(args.snapshot, format="PNG")
    else:
        from .viewer import run

        run(args.seed, args.frames)
