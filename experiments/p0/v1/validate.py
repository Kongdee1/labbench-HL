"""Freeze -> new public sample -> evaluate once -> independently recompute gates."""

from random import SystemRandom
import json
import sys
from . import bench as b, orders
from .gates import report

VERSIONS = ["receipt", "probe", "markers"]
OUT = b.HERE / "validation"
LOCK = OUT / "freeze.json"
PLAN = OUT / "sample.json"
ROWS = OUT / "rows.jsonl.gz"


def frozen():
    return dict(
        runtime=b.fingerprint(VERSIONS),
        harness={n: b.digest(b.HERE / n) for n in ("validate.py", "gates.py")},
    )


def sample():
    it = iter(SystemRandom().sample(range(2**40, 2**41), 1024))
    jobs = []

    def add(k, i, g, n, vs=VERSIONS):
        jobs.append([k, i, g, n, vs])

    for fault in b.FAULTS:
        for i in range(4):
            add("wire", next(it), fault, b.NAMES[i])
    for mode, count in zip(
        ("nominal", "vision", "mechanical", "occupied", "wrong", "bystander"),
        (30, 30, 30, 30, 12, 12),
    ):
        for i in range(count):
            add("box", next(it), mode + "/" + ("AB"[i % 2]), "box")
    for _ in range(64):
        seed = next(it)
        for g in b.GROUPS:
            add("dock", seed, g, "pin")
        add("dock", seed, "combined", "pin", ["receipt", "original", "markers"])
    for n in b.NAMES:
        for i in range(13):
            seed = next(it) if i else 0
            g = "shift" if i else "nominal"
            add("rack", seed, g, n)
            if i < 2:
                add("fine", seed, g, n)
    for i in range(30):
        # Balance physical box conditions within each family as well as across the suite.
        mode = ("nominal", "vision", "mechanical")[(i + i // 6) % 3]
        name = "/".join([b.NAMES[i % 6], mode, "AB"[(i + i // 6) % 2]])
        add("chain", next(it), b.FAULTS[i % 5], name)
    for i, fault in enumerate(orders.BLOCK):
        add("blocked", next(it), fault, b.NAMES[i % 6] + "/nominal/A")
    return jobs


def check(condition):
    if not condition:
        raise ValueError("Lock, environment or planned trials differ")


def verify(rows, cases):
    check(len(rows) == len(cases))
    for row, (kind, seed, group, name, versions) in zip(rows, cases):
        check(
            [row[key] for key in ("kind", "seed", "group", "name", "versions")]
            == [kind, seed, group, name.split("/")[0], versions]
        )
        if kind in ("blocked", "chain", "wire"):
            r = row["result"]
            check(all(r[k] == v for k, v in orders.audit(r).items()))
    return report(rows)


def main(action):
    if action == "freeze":
        OUT.mkdir()
        b.write(LOCK, dict(**b.stamp(), inputs=frozen()))
        return
    check(json.loads(LOCK.read_text())["inputs"] == frozen())
    if action == "draw":
        b.write(PLAN, dict(**b.stamp(), freeze=b.digest(LOCK), cases=sample()))
        return
    data = json.loads(PLAN.read_text())
    check(data["freeze"] == b.digest(LOCK))
    cases = data["cases"]
    if action == "run":
        b.run(cases, ROWS)
        check(json.loads(LOCK.read_text())["inputs"] == frozen())
    if action not in ("run", "audit"):
        raise ValueError(action)
    result = dict(
        rows=b.digest(ROWS), sample=b.digest(PLAN), **verify(b.read(ROWS), cases)
    )
    if action == "run":
        b.write(OUT / "results.json", result)
    else:
        check(result == json.loads((OUT / "results.json").read_text()))
    print(result["gates"])


if __name__ == "__main__":
    main(sys.argv[1])
