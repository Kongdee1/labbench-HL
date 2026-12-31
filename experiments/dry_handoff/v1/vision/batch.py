"""Separate visual follow-up. Only sampling, provenance and storage differ from round one."""

from random import SystemRandom
import sys

from .. import run
from ..physics import sample


def draw(validation):
    if validation:
        groups = dict(
            nominal=30,
            vision=30,
            mechanical=30,
            occupied=30,
            wrong=12,
            bystander=12,
            dim=30,
        )
    else:
        groups = dict(
            nominal=1, vision=3, dim=3, mechanical=1, occupied=2, wrong=1, bystander=1
        )
    nbits = 44 if validation else 42
    rng = SystemRandom()
    used = set()
    rows = {}
    for label, count in groups.items():
        for i in range(count):
            group = "vision" if label == "dim" else label
            start = "AB"[i % 2]
            while True:
                seed = rng.randrange(2**nbits, 2 ** (nbits + 1))
                if seed in used:
                    continue
                used.add(seed)
                if label != "dim" or sample(seed, group, start).contrast <= 0.40:
                    break
            rows[f"{label}-{i+1:02}"] = dict(seed=seed, group=group, start=start)
    return rows


if __name__ == "__main__":
    run.D = run.D / "vision"
    run.FILES += [run.D / "PROTOCOL.md", run.D / "batch.py"]
    run.cases = draw
    if "--output" not in sys.argv:
        sys.argv.extend(["--output", "results/dh1-vision"])
    run.main()
