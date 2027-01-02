"""v2 的冻结与验证。同一套策略在两个装置上各验一次：v1 的数值装置和机械臂整站的接触模型。

    python3 -m experiments.carry.v2.freeze freeze
    python3 -m experiments.carry.v2.freeze lumped 65000000 400
    python3 -m experiments.carry.v2.freeze contact 66000000 40 ../arm
"""

import hashlib
import json
import platform
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from experiments.carry.v1 import freeze as first
from experiments.carry.v1.run import EXPECT, table, trial
from policies.carry_v2 import learned

HERE = Path(__file__).parent
FILES = ("policies/carry_v2/learned.py", "experiments/carry/v2/contact.py", "experiments/carry/v2/PROTOCOL.md")


def digests():
    return {f: hashlib.sha256((first.ROOT / f).read_bytes()).hexdigest() for f in FILES}


def check():
    first.check()
    saved = json.loads((HERE / "freeze.json").read_text())["files"]
    bad = [f for f, h in digests().items() if saved.get(f) != h]
    if bad:
        raise SystemExit(f"Changed after freeze: {bad[0]}")


def dump(name, data):
    (HERE / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def one(job):
    return {**trial(*job, policy=learned.carry), "policy": "v2"}


def lumped(start, n):
    with ProcessPoolExecutor(4) as pool:
        cells = table(pool.map(one, [(c, s) for c in EXPECT for s in range(start, start + n)], chunksize=16))
    total = {"n": sum(c["n"] for c in cells), "pass": sum(c["pass"] for c in cells),
             "false_release": sum(c["verdicts"].get("false-release", 0) for c in cells),
             "damage": sum(c["verdicts"].get("damage", 0) for c in cells),
             "worst": min(cells, key=lambda c: c["pass"] / c["n"])["case"]}
    return {"seeds": [start, start + n], "total": total, "cells": cells}


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "freeze":
        dump("freeze.json", {"files": digests(), "python": platform.python_version(), "platform": platform.platform()})
    else:
        check()
        start, n = int(sys.argv[2]), int(sys.argv[3])
        if what == "lumped":
            data = lumped(start, n)
            print(data["total"])
        else:
            from . import contact
            data = contact.main(sys.argv[4], start, n)
            for k, c in data["cells"].items():
                print(k, c["want"], c["pass"], c["n"], c["verdicts"], c["reasons"], c["seconds"], c["max"], c["min_clearance_mm"])
        dump(f"{what}.json", data)
