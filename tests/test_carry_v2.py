"""带液搬运 v2 的回归测试。接触部分需要 MuJoCo 和机械臂分支的工作树，没有就跳过。"""

import importlib.util
import json
import os
from pathlib import Path

import pytest

from experiments.carry.v1.run import EXPECT, trial
from experiments.carry.v2 import freeze
from policies.carry_v2 import learned

HERE = Path(freeze.__file__).parent
ARM = os.environ.get("ARM_WORKTREE", str(freeze.first.ROOT.parent / "arm"))
contact_only = pytest.mark.skipif(
    importlib.util.find_spec("mujoco") is None or not (Path(ARM) / "experiments/arm_station/v1/handling.py").exists(),
    reason="needs mujoco and the arm worktree")


def test_frozen_files_unchanged():
    freeze.check()


@pytest.mark.parametrize("case", EXPECT)
def test_expectation_holds(case):
    for seed in (7, 8, 9):
        out = trial(case, seed, policy=learned.carry)
        assert out["pass"], out


def test_tested_grip_always_leaves_its_margin():
    c, force = learned.CFG, learned.CFG["grip_n"]
    while force <= c["grip_most"]:
        assert force * 1.15 <= c["grip_most"]
        force += c["grip_step"]


@pytest.mark.parametrize("reading,reason", [({"tilt_deg": 3.0, "slip_mm": 0.0}, "landed-tilted"),
                                            ({"tilt_deg": 0.0, "slip_mm": 0.9}, "landed-slipped")])
def test_a_bad_landing_stops_before_release(reading, reason):
    class Port:
        def advance(self, dt):
            return {"slip_mm": 0.0}

        def go(self, accel, speed):
            pass

        def lower(self):
            return reading
    port = learned.Landing(Port(), learned.CFG)
    port.go(1, 1)
    with pytest.raises(learned.v1.Stop) as err:
        port.lower()
    assert err.value.args[1] == reason


def test_record_meets_the_hard_limits():
    total = json.loads((HERE / "lumped.json").read_text())["total"]
    assert total["false_release"] == total["damage"] == 0
    for key, cell in json.loads((HERE / "contact.json").read_text())["cells"].items():
        if key.startswith("v2/"):
            assert not {"false-release", "damage"} & set(cell["verdicts"]), key


@contact_only
@pytest.mark.parametrize("case,want", [("slippery", "correct"), ("slot-taken", "stopped")])
def test_contact_cell(case, want):
    from experiments.carry.v2.contact import trial as contact_trial
    assert contact_trial((ARM, case, 7, None, "v2"))["verdict"] == want
