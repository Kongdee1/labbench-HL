"""Public-only frozen accounting, phase changes and negative controls."""

from collections import Counter
import io
import json
import random
import shutil
import mujoco as mj
import numpy as np
import pytest

from experiments.arm_metering.v1 import study, motion
from experiments.arm_metering.v1.replay import export

HERE = study.HERE


def test_frozen_draw_and_known_misses():
    freeze = json.loads(study.FREEZE.read_text())
    assert freeze["files"] == study.signatures()
    assert (
        study.base.digest(HERE / freeze["development"] / "rows.jsonl.gz")
        == freeze["rows"]
    )
    validation = HERE / "validation"
    meta = json.loads((validation / "meta.json").read_text())
    assert meta["files"] == freeze["files"]
    expected = random.Random(study.base.digest(study.FREEZE)).sample(
        range(1000000, 2000000000), 20
    )
    assert meta["seeds"] == [0, *expected]
    rows = study.read(validation)
    assert len(rows) == 170
    assert study.summary(rows) == json.loads((validation / "summary.json").read_text())
    assert Counter(r["fault"] for r in rows if r["false_release"]) == {"blind": 5}
    assert {r["name"] for r in rows} == {
        "water500",
        "water1000",
        "glycerolPD",
        "glycerolAir",
        "salt500",
    }
    for name in {r["name"] for r in rows}:
        group = [r for r in rows if r["name"] == name and r["fault"] == "none"]
        assert [r["seed"] for r in group] == meta["seeds"]
        assert len(group[0]["challenges"]) == 6
        for test in group[0]["challenges"].values():
            assert (
                test["rejected"]
                and study.release(test["packets"], name, group[0]["target_mg"]) is None
            )
        for r in group:
            target = r["target_mg"]
            assert r["ok"] and r["accepted"] and not r["false_release"]
            assert abs(r["cup_mg"] - target) <= target * 0.002
            assert r["balance_error_mg"] <= 0.001 and r["max_delta_mg"] <= 1.6
            assert not r["spill_mg"] and not r["foreign_mg"]
            assert study.release(r["packets"], name, target) == r["verification_mg"]
            assert r["motion"]["peak_mm"] <= 0.05 and r["motion"]["peak_deg"] <= 0.1
            assert r["motion"]["speed_fraction"] <= 1
    for r in rows:
        assert r["motion"]["ok"]
        if r["fault"] in study.STOPS:
            assert not r["accepted"] and r["ok"]
        if r["fault"] == "blind":
            assert r["foreign_mg"] == 0.04 and not r["ok"]
    output = io.StringIO()
    export.summary(output)
    assert output.getvalue() == (HERE / "validation.csv").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js needed for V5")
def test_v5_arm_transfer_and_collision_counterexample():
    data = study.plans([0])
    station = motion.Station(data["layout"])
    case = data["runs"][0]
    assert case["name"] == "water500" and case["fault"] == "none"
    result = study.audit(case, station)
    assert result["ok"] and result["motion"]["frames"] > 1000
    phase = (False, False, 0)
    m, d = station.state(case, phase)
    x, y = data["layout"]["docks"][1]
    p = (x, y, data["layout"]["parked"] - 4)
    d.qpos[:] = motion.solve(p)
    mj.mj_forward(m, d)
    assert d.ncon > 0
    with pytest.raises(motion.Invalid, match="contact"):
        station.segment(case, p, p, 1, phase)
    with pytest.raises(motion.Invalid, match="unreachable"):
        motion.solve((3000, 0, 0))
    with pytest.raises(motion.Invalid, match="speed"):
        motion.path((50, 150, 167), (200, 150, 167), 0.001)
    assert np.isfinite(d.qpos).all()


def test_post_weigh_cannot_override_target_tolerance():
    for offset in (2, -2):
        feed = study.packets("sample", 3, 24000, 500 + offset, "normal")
        assert study.release(feed, "sample", 500) is None
