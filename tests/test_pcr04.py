"""V4 mechanical regressions: no fixture weld, real witnesses and original interlocks."""

import mujoco as mj
import numpy as np
import pytest
from experiments.pcr.v4 import study, model, bench, utility
from experiments.pcr.v4.audit import check
from experiments.pcr.v3 import model as v3


@pytest.mark.parametrize("variant", model.VARIANTS)
@pytest.mark.parametrize("kind", v3.SPEC["rack"])
def test_passive_capture_and_compliance(kind, variant):
    m = model.cell_model(kind, (1, 2), (0, 0), variant)
    base = v3.cell_model(kind, (1, 2), (0, 0))
    assert m.nu == base.nu == 5
    assert [m.actuator(i).name for i in range(m.nu)] == [
        base.actuator(i).name for i in range(base.nu)
    ]
    assert not np.any(m.eq_type == mj.mjtEq.mjEQ_WELD)
    assert m.geom("beak").bodyid == m.body("flex").id
    for j in ("tube", "flip", "bend", "side", "rail"):
        assert m.joint(j).id not in m.actuator_trnid[:, 0]
    r, frames, _ = study.probe(
        (variant, 91700, kind, "middle", "normal", [9, 27], "paired")
    )
    assert not r["checks"] and len(frames) == 6
    for i, cols in [(0, [31]), (1, [27, 28]), (2, [25, 26]), (5, [16])]:
        bad = frames.copy()
        bad[i] = frames[i].copy()
        bad[i][:, cols] = 0
        assert check(r, bad)


@pytest.mark.parametrize("axis", ["bend", "side"])
def test_back_is_stiffer(axis):
    a, b = [bench.compliance(v, 20, axis) for v in model.VARIANTS]
    assert a["ok"] and b["ok"] and a["tip_mm"] > b["tip_mm"] > 0


@pytest.mark.parametrize("task", utility.TASKS)
@pytest.mark.parametrize("variant", model.VARIANTS)
def test_same_gripper(task, variant):
    m, _ = utility.tools(task, variant)
    r, f = utility.run(task, variant)
    assert r["reason"] == "ok"
    col = 1 + m.joint("bend").qposadr[0]
    delta = model.LEVER * np.linalg.norm(np.sin(f[:, col : col + 2]), axis=1)
    assert delta.max() <= r["deflection_mm"] + 1e-6
    if task in ("under", "top"):
        assert r["deflection_mm"] < 0.001
