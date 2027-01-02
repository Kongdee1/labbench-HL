"""幅度梯度、去掉一条规则的对照、参考砝码选型和已知盲区。结果写 sweep.json，不设通过线。"""

import copy
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from policies.carry_v1.learned import CFG

from .plant import PARAMS
from .run import BLIND, table, trial

HERE = Path(__file__).parent
SIZES = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.5)
MASSES = (10, 20, 50, 100)
# 每条规则配一种它本该拦住的情况；leak 的幅度取限值附近。
WITHOUT = {"bound": ("leak-edge", 1.05), "departure": ("leak-edge", 1.1), "second-look": ("slot-taken", None),
           "lid-angle": ("lid-false-latch", None), "channels": ("one-channel", None)}
FRICTION = (0.03, 0.05, 0.07, 0.09, 0.11, 0.13, 0.15, 0.2)


def _job(job):
    label, case, seed, cfg, params, size = job
    return label, trial(case, seed, "learned", cfg, params, size)


def jobs(seeds):
    for s in seeds:
        for m in SIZES:
            yield f"size:{m}", "leak-edge", s, None, None, m
        for rule, (case, size) in WITHOUT.items():
            yield f"with:{rule}", case, s, None, None, size
            yield f"without:{rule}", case, s, {**CFG, "skip": (rule,)}, None, size
        for g in MASSES:
            p = copy.deepcopy(PARAMS)
            p["carry"]["reference_g"] = [g, g]
            yield f"reference:{g}", "normal", s, None, p, None
        for mu in FRICTION:
            p = copy.deepcopy(PARAMS)
            p["carry"]["friction"] = [mu, mu]
            yield f"friction:{mu}", "normal", s, None, p, None
        for c in BLIND:
            yield f"blind:{c}", c, s, None, None, None


def main(start, n):
    out = {}
    with ProcessPoolExecutor(4) as pool:
        for label, r in pool.map(_job, jobs(range(start, start + n)), chunksize=32):
            out.setdefault(label, []).append(r)
    cells = {k: {f: v for f, v in table(rows)[0].items() if f not in ("policy", "want", "pass")}
             for k, rows in out.items()}
    small = {k: f"{sum(r['verdict'] == 'correct' for r in v if r['net'] == 500)}/{sum(r['net'] == 500 for r in v)}"
             for k, v in out.items() if k.startswith(("reference", "size"))}
    return {"seeds": [start, start + n], "cells": cells, "correct_at_500mg": small}


if __name__ == "__main__":
    result = main(int(sys.argv[1]), int(sys.argv[2]))
    if len(sys.argv) > 3:
        (HERE / sys.argv[3]).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    for k, v in result["cells"].items():
        print(f"{k:22}{v['n']:5} {v['verdicts']} {v['reasons']} {result['correct_at_500mg'].get(k, '')}")
