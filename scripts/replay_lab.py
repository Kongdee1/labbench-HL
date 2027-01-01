"""Run a single local H3 or MO3 simulation outside the archived studies."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from experiments.device_handoff.v2 import study as h2
from experiments.device_handoff.v3 import routing, judge
from experiments.mobile_order.v3 import study as mo
from experiments.mobile_order.v3 import fleet, stock, volume


def handoff(folder, seed, scene, spares):
    if scene in routing.EXTRA:
        expected = 2 if scene == "third" else 1
        if spares is not None and spares != expected:
            raise ValueError(f"{scene} requires {expected} spare(s)")
        spares = expected
    if spares is None:
        spares = 1
    orders = h2.work(seed, False)
    with h2.workers() as (play, step):
        refs = h2.control(step, orders)
        before = play(
            folder / "h2", orders, "blackout" if scene in routing.EXTRA else scene
        )
        prior = h2.review(before, refs)
        if not prior["ok"]:
            raise ValueError(prior["issues"])
    prior["group"] = "fresh"
    with routing.workers() as (play, _):
        jobs = play(folder / "h3", orders, spares, scene)
        result = judge.review(jobs, refs, prior, scene, spares)
    result["h2"] = prior
    return result


def room(folder, seed, scene):
    tuning = mo.c3.load(mo.LOCK)["development"]["tuning"]
    packs = (
        None
        if scene in ("full", "missing_tip")
        else stock.Magazine(folder / "stock.sqlite", 1)
    )
    with mo.mo2.dispatch() as command, volume.feedback(tuning) as step:
        p = stock.Order(seed, scene, step, packs)
        try:
            row = p.execute(command)
            row["issues"] = mo.mo2.assess(p, row)
            row["stock"] = packs.events() if packs else []
            row["tuning"] = tuning
            return row
        finally:
            p.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="mode", required=True)
    for k, choices in (
        ("fleet", fleet.SCENES),
        ("room", mo.mo2.MODES),
        ("handoff", (*routing.SCENES, *routing.EXTRA)),
    ):
        cmd = sub.add_parser(k)
        cmd.add_argument("scene", choices=choices)
        cmd.add_argument("--seed", type=int, default=78001)
        cmd.add_argument("--output", type=Path)
        if k == "handoff":
            cmd.add_argument("--spares", type=int, choices=(0, 1, 2))
        if k == "fleet":
            cmd.add_argument("--serial", action="store_true")
    a = cli.parse_args()
    with TemporaryDirectory() as tmp:
        folder = a.output or Path(tmp) / "example"
        folder.mkdir(parents=True, exist_ok=False)
        if a.mode == "handoff":
            row = handoff(folder, a.seed, a.scene, a.spares)
        elif a.mode == "fleet":
            row = fleet.run(a.seed, a.scene, not a.serial, bool(a.output))
            (folder / "fleet.xml").write_text(fleet.xml())
        else:
            row = room(folder, a.seed, a.scene)
        if a.output:
            (folder / "record.json").write_bytes(mo.c3.document(row))
        print(
            json.dumps(
                {
                    k: v
                    for k, v in row.items()
                    if k not in ("frames", "trace", "images", "h2")
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return int(bool(row["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
