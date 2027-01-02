"""冻结与验证。freeze 记录哈希；validate 先核哈希，再用新起点跑完整清单、整单和幅度扫描。"""

import hashlib
import json
import platform
import sys
from pathlib import Path

from . import order, sweep
from .run import EXPECT, SETS, table
from .run import sweep as trials

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
FILES = ("policies/carry_v1/learned.py", "policies/carry_v1/fixed.py", "experiments/carry/v1/plant.py",
         "experiments/carry/v1/params.json", "experiments/carry/v1/run.py", "experiments/carry/v1/order.py",
         "experiments/carry/v1/sweep.py", "experiments/cerebellum/v1/plants.py")


def digests():
    return {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES}


def check():
    saved = json.loads((HERE / "freeze.json").read_text())["files"]
    bad = [f for f, h in digests().items() if saved.get(f) != h]
    if bad:
        raise SystemExit(f"Changed after freeze: {bad[0]}")


def dump(name, data):
    (HERE / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def validate(start, n):
    check()
    cells = table(trials(range(start, start + n)))
    total = {w: {"n": sum(c["n"] for c in cells if c["policy"] == w),
                 "pass": sum(c["pass"] for c in cells if c["policy"] == w),
                 "false_release": sum(c["verdicts"].get("false-release", 0) for c in cells if c["policy"] == w),
                 "damage": sum(c["verdicts"].get("damage", 0) for c in cells if c["policy"] == w)} for w in SETS}
    dump("validation.json", {"seeds": [start, start + n], "expect": EXPECT, "total": total, "cells": cells})
    dump("orders.json", order.main(start + 1_000_000))
    dump("sweep.json", sweep.main(start + 2_000_000, n))
    return total


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        dump("freeze.json", {"files": digests(), "python": platform.python_version(), "platform": platform.platform()})
    else:
        print(json.dumps(validate(int(sys.argv[2]), int(sys.argv[3])), indent=1))
