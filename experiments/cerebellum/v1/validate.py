"""冻结后在新起点上验证。先核哈希，再跑完整清单，结果写 validation.json。"""

import json
from pathlib import Path

from . import freeze
from .library_params import rests_on
from .run import EXPECT, sweep, table

HERE = Path(__file__).parent


def main(start=7_000_000, n=400, workers=4):
    freeze.check(HERE / "freeze.json")
    rows = sweep(range(start, start + n), workers=workers)
    cells = table(rows)
    summary = {
        "seeds": [start, start + n],
        "by_policy": {
            w: {
                "pass": sum(c["pass"] for c in cells if c["policy"] == w),
                "n": sum(c["n"] for c in cells if c["policy"] == w),
                "false_release": sum(c["verdicts"].get("false-release", 0) for c in cells if c["policy"] == w),
                "damage": sum(c["verdicts"].get("damage", 0) for c in cells if c["policy"] == w),
            }
            for w in ("fixed", "learned")
        },
        "rests_on": rests_on(),
        "cells": sorted(cells, key=lambda c: (c["group"], c["case"], c["policy"])),
    }
    (HERE / "validation.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    return summary


if __name__ == "__main__":
    import sys
    out = main(*(int(a) for a in sys.argv[1:]))
    print(json.dumps(out["by_policy"], indent=2))
    for c in out["cells"]:
        if c["pass"] < c["n"]:
            print(c["group"], c["case"], c["policy"], f"{c['pass']}/{c['n']}", c["verdicts"], c["reasons"])
