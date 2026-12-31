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


def test_marker_anomalies_inhibit_probe():
    from experiments.arm_tasks.v1.flow.marked.study import register

    assert register([]) is None
    assert register([[0, 0], [1, 1], [0, 1]]) is None
    assert register([[4.2, 0]] * 3) is None
    assert register([[0, 0], [0, 0], [float("inf"), 0]]) is None
    assert register([[1, 2], [1.04, 2], [3.5, 2]]) == pytest.approx([0.00102, 0.002])


def test_paired_draw_and_fresh_arm_order_records():
    from experiments.arm_tasks.v1.flow.marked import study as marked

    frozen = read(marked.FREEZE)
    assert frozen["inputs"]["files"] == marked.signature()["files"]
    assert (
        study.arm.digest(marked.HERE / frozen["development"] / "rows.json")
        == frozen["rows"]
    )
    folder = marked.HERE / "validation"
    rows = read(folder / "rows.json")
    jobs = [list(j) for j in marked.jobs("validation")]
    assert len(rows) == len(jobs) == 93
    assert jobs == read(folder / "meta.json")["jobs"]
    assert jobs == [
        [r[k] for k in ("variant", "group", "name", "mode", "seed")] for r in rows
    ]
    assert read(folder / "summary.json") == [
        {k: v for k, v in r.items() if k != "result"} for r in rows
    ]
    paired = {"marked": set(), "blind": set()}
    for r in rows:
        data = r["result"]
        if r["variant"] == "sensor":
            assert (
                data["steps"] == 0
                and not data["moves"]
                and data["reason"] == "unregistered"
            )
            continue
        if r["group"] == "P1":
            assert orders.audit(data, r["mode"]) == r["ok"]
            if r["mode"] in orders.BLOCK:
                assert not data["closed"] and r["ok"]
                continue
            pin = data["stages"]["pin"]
        else:
            assert wire.audit(data)["ok"] == r["ok"]
            if r["group"] == "wire":
                assert r["ok"]
                continue
            pin = next(e["outcome"] for e in data["log"] if e["event"] == "dock")
        paired[r["variant"]].add((r["group"], r["name"], r["mode"], r["seed"]))
        assert pin["attempts"] <= 25 and pin["seconds"] <= 30 and pin["peak_z_n"] <= 15
        if r["variant"] == "marked":
            assert tuple(pin["registered_m"]) == marked.register(pin["readings"])
            assert r["ok"] and pin["success"] and pin["error_at_hold"] <= 1
        else:
            assert "registered_m" not in pin
    assert paired["blind"] == paired["marked"] and len(paired["marked"]) == 27
