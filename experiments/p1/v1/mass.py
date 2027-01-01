"""Synthetic independent readings. All values in mg, samples at 10 Hz."""

from random import Random
from math import exp, cos
from pathlib import Path
import json

SPEC = json.loads(
    (Path(__file__).resolve().parents[3] / "library/instruments/v1.json").read_text()
)["wxs"]["spec"]
MAX = SPEC["capacityG"] * 1000
RES = SPEC["resolutionMG"]
TARGET = 14060
GOOD = ("normal", "ring", "spike")
FAULT = (
    "light",
    "heavy",
    "bias",
    "gain",
    "contact",
    "overload",
    "stale",
    "no_ref",
    "identity",
    "unstable",
    "tare_busy",
)


def run(policy, seed, mode, mg=None):
    r = Random(seed)
    item = f"box-{r.getrandbits(48):012x}"
    if mg is None and mode in ("light", "heavy"):
        mg = TARGET + r.uniform(18, 46) * (-1 if mode == "light" else 1)
    gain = 1.003 if mode == "gain" else 1
    if mg is None:
        mg = TARGET / gain
    packets = []
    for i in range(2):
        tare = r.uniform(22000, 49500) if mode != "overload" else 210000
        zero = r.uniform(-3, 3)

        def trace(load):
            phase = r.uniform(0, 6.28)
            spike = r.randrange(12, 16)
            values = []
            for k in range(16):
                amp = 100 * exp(-k / 2.2) if mode == "ring" else 2 * exp(-k / 2)
                if mode == "unstable":
                    amp = 13
                noise = r.gauss(0, 0.16) + amp * cos(phase + k * 1.9)
                if mode == "spike" and k == spike:
                    noise += r.choice([-1, 1]) * 34
                values.append(round(round((load * gain + zero + noise) / RES) * RES, 2))
            return values

        gross = tare + mg + (7 if mode == "bias" and i else 0)
        packets.append(
            dict(
                channel=i,
                item="other" if mode == "identity" and i else item,
                tare_clear=mode != "tare_busy",
                contact=mode == "contact",
                age_s=4 if mode == "stale" else 0.05,
                overload=gross > MAX,
                tare=trace(tare),
                gross=trace(gross),
                reference=[] if mode == "no_ref" and i else trace(tare + 10000),
            )
        )
    net = policy.weigh(packets, item, TARGET)
    return dict(
        ok=net is not None,
        net_mg=net,
        true_mg=mg,
        target_mg=TARGET,
        item=item,
        packets=packets,
    )
