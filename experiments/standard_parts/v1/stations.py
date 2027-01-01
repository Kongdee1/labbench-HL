"""Local hinge motion and dry handoff diagnostics. No hardware transport."""

import csv
import json
import math
import subprocess
from experiments.contact.v7 import cycle, run
from .cell import HIGH, LOW, SPEED, HERE, ROOT, SPEC, TOOLS, G, development
from .run import digest, contact, CONFIG


class LimitedCycle(cycle.Cycle):
    """Interpolate each legacy command. Keep contact, dwell and force checks at every substep."""

    def step(self, p, stage, closing=False, seat=None):
        world = (p[0], p[1], p[2] + TOOLS["blade5"]["hinge_z_mm"])
        if not all(LOW[i] <= v <= HIGH[i] for i, v in enumerate(world)):
            raise cycle.Stop("travel")
        start = self.tool or p
        n = max(
            1,
            *(
                math.ceil(abs(b - a) / (v * cycle.DT))
                for a, b, v in zip(start, p, SPEED)
            ),
        )
        for j in range(1, n + 1):
            cmd = tuple(a + (b - a) * j / n for a, b in zip(start, p))
            measured = super().step(cmd, stage, closing, seat)
            if measured >= cycle.PRESTOP and stage in ("open", "press"):
                raise cycle.Stop("prestop")
        return measured


def hinge():
    rows = []
    for group in ("leaf", "seat", "tolerance"):
        jobs = [job for job in run.jobs() if job[0] == group]
        for _, i, case, leaf, seat in (jobs[0], jobs[-1]):
            seed = run.CFG["seed"] + i
            for cls in (cycle.Cycle, LimitedCycle):
                trace = []
                outcome = cls(case, leaf, seed, trace).run(seat)
                vmax = [
                    max(abs(a[k] - b[k]) for a, b in zip(trace, trace[1:])) / cycle.DT
                    for k in (1, 2, 3)
                ]
                rows.append(
                    dict(
                        group=group,
                        index=i,
                        seed=seed,
                        variant=cls.__name__,
                        peak_mm_s=vmax,
                        **outcome,
                    )
                )
    return rows


def transfer(row):
    """Offline filter only. An 'end' event cannot cancel collision evidence."""
    n = TOOLS["tray"]["checks"]
    if row["v3_stop"] != "end":
        return "stopped"
    if int(row["v3_collision_pairs"]) != 0:
        return "collision"
    if (
        int(row["v3_checks"]) != n
        or int(row["v3_seated"]) != n
        or row["v3_passed"] != "1"
    ):
        return "unconfirmed"
    return "eligible"


def receipt(task, tool, order, observed, *, fresh, ready, unique, verified, mass_g):
    """Simulated intake of one upstream receipt. Unknown or missing evidence must not authorize motion."""
    if not tool or SPEC["routes"].get(task) != tool:
        return "unsupported"
    if not (isinstance(order, str) and order.strip() and order == observed):
        return "identity"
    if not all(v is True for v in (fresh, ready, unique, verified)):
        return "hold"
    if tool in ("flat", "step", "meter"):
        limit = (
            TOOLS["meter"]["gross_g"] if tool == "meter" else G["friction_payload_g"]
        )
        if (
            type(mass_g) not in (int, float)
            or not math.isfinite(mass_g)
            or not 0 < mass_g <= limit
        ):
            return "mass"
    else:
        return "dedicated_check"
    return "eligible"


def main():
    path = ROOT / "experiments/multilevel/v3/comparison.csv"
    with path.open() as f:
        history = [
            dict(index=r["index"], decision=transfer(r)) for r in csv.DictReader(f)
        ]
    file = HERE / "dock_short.py"
    cases = [(seed, group) for group in contact.GROUPS["dock"] for seed in (701, 702)]
    with development():
        paired = contact.batch(("dock", "short", file.read_bytes(), cases))
    meter = json.loads(subprocess.check_output(["node", HERE / "meter.mjs"]))
    data = dict(
        stage="development",
        config=digest(CONFIG),
        commit=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        dock=[dict(sha256=digest(file), **row) for row, _ in paired],
        hinge=hinge(),
        meter=meter,
        history=history,
        source=digest(path),
    )
    print(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
            default=lambda v: v.item(),
        )
    )


if __name__ == "__main__":
    main()
