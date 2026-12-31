"""Run a user-specified dry service graph against MO1. No scoring or device I/O."""

import argparse
import json
import math
import re
from graphlib import TopologicalSorter
from pathlib import Path

from .v1.run import LOCK, code, sha, worker
from .v1.station import Room

EXAMPLE = Path(__file__).with_name("order.json")


def validate(job):
    if not isinstance(job, dict) or set(job) != {
        "item",
        "source",
        "needs",
        "ports",
        "xy",
    }:
        raise ValueError("Only the five dry order fields are allowed")
    needs, ports, xy = job["needs"], job["ports"], job["xy"]
    if not all(isinstance(x, dict) for x in [needs, ports, xy]):
        raise ValueError("Invalid order maps")

    def name(s):
        return isinstance(s, str) and re.fullmatch("[A-Za-z0-9_-]{1,32}", s)

    if not name(job["item"]) or not name(job["source"]):
        raise ValueError("Missing carrier or home")
    if (
        not ({"read"} <= needs.keys() <= {"inspect", "read", "size", "image"})
        or ports.keys() != needs.keys()
    ):
        raise ValueError("Expected a virtual read and optional dry inspection services")
    sites = {job["source"]}
    for task, dependencies in needs.items():
        if not isinstance(dependencies, list) or not all(
            name(d) and d in needs for d in dependencies
        ):
            raise ValueError("Unknown prerequisite")
        options = ports[task]
        if not isinstance(options, list) or not 1 <= len(options) <= 4:
            raise ValueError("Need one to four ports per service")
        for s in options:
            if not name(s) or s in sites:
                raise ValueError("Duplicate or unnamed station")
            sites.add(s)
    tuple(TopologicalSorter(needs).static_order())  # Reject cycles before reservation.
    if sites != xy.keys() or not all(
        isinstance(p, list)
        and len(p) == 2
        and all(
            type(x) in (float, int) and math.isfinite(x) and 0 <= x <= limit
            for x, limit in zip(p, [8, 6])
        )
        for p in xy.values()
    ):
        raise ValueError(
            "Expected all station coordinates in the illustrative 8 x 6 m room"
        )


def simulate(job, busy=()):
    validate(job)
    if not set(busy) <= job["xy"].keys() - {job["source"]}:
        raise ValueError("Unknown or reserved home station")
    freeze = json.loads(LOCK.read_text())
    policy = freeze["selected"][2]
    if (
        sha(code(policy))
        != freeze["files"][f"policies/mobile_order/{policy}.py"]["sha256"]
    ):
        raise RuntimeError("Policy changed")
    room = Room(7, "combined")
    room.job = job
    room.item = job["item"]
    room.site = room.owner = room.source = job["source"]
    room.target = "read"
    room.closed = set(busy)
    trace = []
    with worker(policy) as query:
        msg = {"job": job}
        for _ in range(200):
            command = query(**msg)
            response = room.event(*command)
            trace.append([command, response])
            if room.stage in ("finished", "stopped"):
                break
            msg = {"reply": response}
    return dict(
        mode="dry-demo",
        completed=room.finished,
        owner=room.owner,
        route=room.visited,
        actions=len(trace),
        results=room.posted,
        trace=trace,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", nargs="?", type=Path, default=EXAMPLE)
    ap.add_argument("--busy", action="append", default=[])
    ap.add_argument("--trace", action="store_true")
    args = ap.parse_args()
    try:
        result = simulate(json.loads(args.file.read_text()), args.busy)
    except ValueError as e:
        ap.error(str(e))
    if not args.trace:
        del result["trace"]
    print(json.dumps(result, indent=2))
    if not result["completed"]:
        raise SystemExit(1)
