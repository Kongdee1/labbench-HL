"""Check the two order series without modifying the original P0 or P1 archives."""

from copy import deepcopy
import json
import random

import pytest

from experiments.arm_tasks.v1.flow.recheck import study
from experiments.arm_tasks.v1.flow import orders
from experiments.p0.v1 import orders as wire


def read(path):
    return json.loads(path.read_text())


@pytest.mark.parametrize(
    "module,low,high", [(study.first, 10**7, 10**9), (study, 10**9, 2 * 10**9)]
)
def test_order_inputs_draw_and_receipts(module, low, high):
    freeze = read(module.FREEZE)
    assert freeze["inputs"]["files"] == module.signature()["files"]
    new = module is study
    filename = "rows.json" if new else "rows.jsonl.gz"
    assert (
        study.arm.digest(module.HERE / freeze["development"] / filename)
        == freeze["rows"]
    )
    folder = module.HERE / "validation"
    rows = read(folder / filename) if new else study.bench.read(folder / filename)
    jobs = read(folder / "meta.json")["jobs"]
    seeds = random.Random(study.arm.digest(module.FREEZE)).sample(range(low, high), 45)
    assert jobs == [[*c, s] for c, s in zip(study.first.cases(), seeds, strict=True)]
    assert [[r[k] for k in ("group", "name", "mode", "seed")] for r in rows] == jobs
    assert [{k: v for k, v in r.items() if k != "result"} for r in rows] == read(
        folder / "summary.json"
    )
    for r in rows:
        result = r["result"]
        if r["group"] == "P1":
            assert orders.audit(result, r["mode"]) == r["ok"]
            if r["mode"] in orders.BLOCK:
                assert not result["closed"]
        else:
            assert wire.audit(result)["ok"] == r["ok"]
            if r["group"] == "P0":
                acts = [e["outcome"] for e in result["log"] if "outcome" in e]
                assert (
                    acts[1]["peak_z_n"] <= 15
                    and acts[1]["seconds"] <= 30
                    and acts[1]["attempts"] <= 25
                )
                if r["ok"]:
                    assert len(acts) == 4 and acts[-1]["from_s"] == acts[0]["to_s"]
                    assert len(acts[2]["legs"]) == 2
                else:
                    assert not result["log"][-1]["closed"]
                    assert result["stop"] == "dock" and len(acts) == 2


def test_original_pin_misses_have_separate_replays():
    prior = read(study.first.HERE / "validation/summary.json")
    known = {r["seed"] for r in prior if not r["ok"]}
    rerun = read(study.HERE / "regression/rows.json")
    fresh = read(study.HERE / "validation/summary.json")
    assert len(known) == 2 and known == {r["seed"] for r in rerun}
    assert known.isdisjoint(r["seed"] for r in fresh)
    assert all(r["ok"] and wire.audit(r["result"])["ok"] for r in rerun)


def test_scan_and_fault_boundaries():
    rows = read(study.first.HERE / "dev2/summary.json")
    assert len(rows) == 45
    tests = {
        r["mode"]: r["result"]
        for r in study.bench.read(study.first.HERE / "dev2/rows.jsonl.gz")
        if r["group"] == "P1"
    }
    for key in ("full", "moved"):
        case = deepcopy(tests[key])
        assert orders.audit(case, key)
        assert not orders.pick_home(case["stages"]["scan"]["frames"])
        case["stages"]["return"] = {"ok": True}
        assert not orders.audit(case, key)
    swap = tests["swap"]["stages"]["scan"]["frames"]
    assert orders.pick_home(swap)[0] > 790
    for fault in ("stale", "nan", "collision", "reserved"):
        pair = deepcopy(swap)
        if fault == "stale":
            pair[0]["epoch"] = 0
        elif fault == "nan":
            pair[0]["xy"]["B"][0] = float("nan")
        elif fault == "collision":
            pair[0]["xy"]["A"] = pair[0]["xy"]["B"]
        else:
            pair[1]["reserved"] = True
        assert orders.pick_home(pair) is None
