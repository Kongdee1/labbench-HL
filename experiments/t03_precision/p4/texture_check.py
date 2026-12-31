"""Supplemental single-frame sensitivity only. No control or benchmark changes.

500 uncalibrated-shape replicates per law. Replace 16-column blocks by
irregular 8..24 column patches. Compare the old mean and the frozen fit on
identical images. No retries, clock, work-meter noise or reference error.
"""

import json
import secrets
import sys

import numpy as np

from run_p4 import HERE, chosen, check, sha, write
from dual import profile

LAWS = ("uniform", "gaussian", "skew")
N = 500


def render(rng, law):
    # Ideal 800 mg/mL density. Height of the centre of the capture band
    # is derived from a uniformly random volume between 0.6 and 2.6 mL.
    span = 3200
    centre = int(rng.integers(640, 2774))
    truth = round(centre * 2400000 / span)
    lengths = rng.integers(8, 25, 120)
    z = rng.random(len(lengths))
    if law == "uniform":
        patches = (2 * z - 1) * np.sqrt(3)
    elif law == "gaussian":
        patches = rng.normal(size=len(z))
    else:
        patches = -np.log1p(-z) - 1
    x = np.linspace(-1, 1, 896)
    signal = rng.uniform(-25, 25) * x - rng.uniform(15, 35) * (x * x - (x * x).mean())
    noise = 14 * np.repeat(patches, lengths)[:896]
    edge = 112 - np.rint(signal + noise).astype(int)
    mono = np.where(np.arange(224)[:, None] < edge, 210, 60).astype("uint8")
    return mono.tobytes(), (centre, span), truth


def main():
    check()
    path = HERE / "texture-plan.json"
    config = dict(
        method=sha(HERE / "texture_check.py"),
        freeze=sha(HERE / "freeze.json"),
        laws=list(LAWS),
        n=N,
    )
    if sys.argv[1:] == ["draw"]:
        write(path, config | dict(root=secrets.token_hex(16)))
        return
    plan = json.loads(path.read_text())
    assert plan == config | dict(root=plan["root"])
    rng = np.random.default_rng(int(plan["root"], 16))
    power = chosen()
    result = {}
    for law in LAWS:
        errors = {"mean": [], "fit": []}
        for _ in range(N):
            strip, band, truth = render(rng, law)
            for key, p in [("mean", 0), ("fit", power)]:
                m, _ = profile(strip, band, 800, p)
                errors[key].append(None if m is None else m - truth)
        result[law] = {
            k: dict(
                invalid=v.count(None),
                stopped=sum(x is None or abs(x) > 2500 for x in v),
                missed5=sum(x is not None and abs(x - 5000) <= 2500 for x in v),
                errors_ug=v,
            )
            for k, v in errors.items()
        }
    for law, methods in result.items():
        print(
            law,
            [(k, v["invalid"], v["stopped"], v["missed5"]) for k, v in methods.items()],
        )
    write(HERE / "texture-check.json", result)


if __name__ == "__main__":
    main()
