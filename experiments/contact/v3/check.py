"""Public dry-run entry point. Keep contact quality separate from task outcomes."""

import argparse
import json
from .bench import trial
from .model import A, PARTS
from .run import pin


def warnings(row):
    flags = []
    # Post hoc diagnostic threshold only. Not a material property or a pass rule.
    if row["max_pad_overlap_mm"] > 0.20:
        flags.append("inspect_contact_overlap")
    if row["max_z_mm_s"] > A["max_z_speed"]:
        flags.append("inspect_actual_z_speed")
    return flags


def check(name, seed):
    fine = trial(name, seed, 0.00025)
    coarse = trial(name, seed, 0.0005)
    outcome = ("picked", "seated")
    return dict(
        public_seed=seed,
        profile="dry_empty",
        inputs=pin(),
        calibrated=False,
        fine=fine,
        comparison=coarse,
        warnings_fine=warnings(fine),
        warnings_comparison=warnings(coarse),
        verdict_changed=any(fine[k] != coarse[k] for k in outcome),
        abs_change={
            k: round(abs(fine[k] - coarse[k]), 6)
            for k in (
                "peak_z_n",
                "peak_single_contact_n",
                "error_mm",
                "max_pad_overlap_mm",
            )
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("name", choices=PARTS)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    print(json.dumps(check(a.name, a.seed), indent=2, allow_nan=False))
