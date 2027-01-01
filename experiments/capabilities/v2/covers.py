"""Separate deterministic light-cap feasibility study. Never mixed with C2 scores."""

from hashlib import sha256
from pathlib import Path
import json
import platform
from experiments.p1.v1.device import GuardedCap, AXES, CORNERS, cycle, model
from policies.capabilities_v2 import lid
from .station import channel, HERE, ROOT


class Limited(GuardedCap):
    def step(self, *args, **kwargs):
        reading = super().step(*args, **kwargs)
        if reading >= 5.55:
            raise cycle.Stop("guard")
        return reading


def trial(step, seed, offset, profile):
    release, seat = profile
    rows = []
    c = Limited((offset, release, 100, 1.0), model.Leaf(), seed, rows)
    c.press = lid.press
    outcome = c.run(seat)
    passed = False
    if outcome["stop"] == "ok":
        pivot = next(i for i, r in enumerate(rows) if r[0] == "return")
        opened, closed = rows[:pivot], rows[pivot:]

        def observe(trace):
            return dict(angles=[x[4] for x in trace], force=[x[5] for x in trace])

        left = step(
            "OPEN05", dict(**observe(opened), retracted=opened[-1][0] == "away")
        )
        right = step("OPEN06", dict(**observe(closed), latch=bool(closed[-1][-1])))
        passed = (
            "change" in left
            and "change" in right
            and outcome["held"]
            and outcome["closed"]
        )
    return dict(
        seed=seed,
        offset=offset,
        profile=profile,
        outcome=outcome,
        passed=passed,
        peak=max(r[5] for r in rows),
        trace=sha256(repr(rows).encode()).hexdigest(),
    )


def main():
    paths = [
        HERE / "covers.py",
        Path(lid.__file__),
        Path(cycle.__file__),
        Path(model.__file__),
        ROOT / "experiments/p1/v1/device.py",
        ROOT / "experiments/p1/v1/policies/adaptive.py",
        ROOT / "policies/capabilities_v1/motion.py",
        *(ROOT / "experiments/contact/v6").glob("*.py"),
    ]
    with channel("combined") as step:
        rows = [
            trial(step, 53000 + i, pos, profile)
            for i, pos in enumerate(AXES + CORNERS)
            for profile in [(3, 3.5), (7, 14), (28, 27), (3, 14)]
        ]
    data = dict(
        python=platform.python_version(),
        files={
            str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths)
        },
        guard=5.55,
        limit=6.0,
        rows=rows,
    )
    path = HERE / "covers.json"
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if path.exists():
        assert path.read_text() == text
    else:
        path.write_text(text)
    from collections import Counter

    print(Counter((r["profile"], r["outcome"]["stop"], r["passed"]) for r in rows))
    print("peak", max(r["peak"] for r in rows))


if __name__ == "__main__":
    main()
