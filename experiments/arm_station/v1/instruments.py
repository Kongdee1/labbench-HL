"""Synthetic residue readings, sealed-path replacement and independent lid actuator."""

from random import Random
from . import policy


def inspect(seed, tag, residue, mode="", used=False):
    rng = Random(f"optic/{seed}/{tag}")

    def signal(value):
        return round(value + rng.uniform(-0.002, 0.002), 3)

    return dict(
        id=tag,
        age_s=0.04,
        certified=mode != "certificate",
        used=used,
        blank=signal(0),
        standard=signal(0.04) if mode != "sensor" else 0,
        legacy_flag=residue >= 0.1,
        readings=[signal(residue) for _ in range(3)],
    )


def clean(seed, item, amount, mode):
    # A failed path is discarded intact. A second measurement is mandatory.
    samples = []
    isolated = 0.0
    for index in range(2):
        tag = f"{item}-path-{index}"
        packet = inspect(seed, tag, amount, mode, index == 0 and mode == "previous")
        state = policy.screening(packet, tag)
        samples.append(dict(report=packet, state=state))
        if state != "replace" or index:
            break
        isolated = amount
        amount = 0.04 if mode == "persistent" else 0.0
    return dict(
        samples=samples,
        isolated_mg=isolated,
        remaining_mg=amount,
        seconds=1.2 * len(samples) + 3 * index,
        state=state,
        tag=tag,
    )


def lid(seed, opening, angle, blocked):
    # Powered cap fixture. Read encoder and latch after the radial tool retracts.
    rng = Random(seed)
    target = 112 if opening else 0
    speed = 0.0
    for tick in range(300):
        error = target - angle
        speed += 0.22 * (max(-78, min(78, error * 9)) - speed)
        if blocked and tick >= 35:
            return dict(
                angle=angle,
                latch=False,
                ok=False,
                seconds=(tick + 1) * 0.01,
                reason="obstruction",
            )
        angle = max(0, angle + speed * 0.01)
        encoder = angle + rng.uniform(-0.08, 0.08)
        latch = not opening and angle <= 0.45
        if abs(target - encoder) < 0.35 and abs(speed) < 1.5 and (opening or latch):
            return dict(
                angle=angle,
                latch=latch,
                ok=True,
                seconds=(tick + 1) * 0.01,
                reason="ok",
            )
    return dict(angle=angle, latch=False, ok=False, seconds=3, reason="timeout")
