"""Run one extra public synthetic episode at a chosen target, outside the archive."""

import argparse
from dataclasses import replace
from pathlib import Path
from PIL import Image
from plant import GROUPS, FAULTS, sample, trial
from evaluate import frozen, policies


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=GROUPS, default="bursts")
    parser.add_argument(
        "--target-mg", type=int, choices=(500, 1000, 2000), default=1000
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fault", choices=FAULTS, default="")
    parser.add_argument("--images", type=Path)
    args = parser.parse_args()
    s = replace(
        sample(args.profile, args.seed, True, args.fault), target=args.target_mg * 1000
    )
    frames = []
    result = trial(s, policies(frozen())["adaptive"], frames)
    if args.images:
        args.images.mkdir(parents=True, exist_ok=False)
    print("time_s   command_ug    audit_inside_mg")
    for i, (image, t, action, inside, _) in enumerate(frames):
        print(f"{t:6.2f}   {action!s:12}  {inside/1000:10.3f}")
        if args.images:
            Image.frombytes("RGB", (76, 60), image).save(args.images / f"{i:02}.png")
    print(result)


if __name__ == "__main__":
    main()
