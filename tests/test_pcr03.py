"""Public mechanical regressions only. No discovery using validation samples."""

import numpy as np
import pytest
from experiments.pcr.v3 import utility
from experiments.pcr.v3.audit import survey, trace, FAULTS, ORDER
from experiments.pcr.v3.study import DEV, SPEC, probe
from experiments.pcr.v3.model import SUB, STEP, DT, cell_model


@pytest.mark.parametrize("kind", SPEC["rack"])
def test_coupling_positive_and_corrupt_evidence(kind):
    m = cell_model(kind, (1, 2), (0, 0))
    assert STEP * SUB == DT and m.nu == 5
    assert m.geom("beak").bodyid == m.body("head").id
    assert m.joint("flip").id not in m.actuator_trnid[:, 0]
    r, frames, _ = probe((DEV, kind, "middle", "normal", SPEC["loads"]["nominal"]))
    assert r["checks"] == []
    assert [o["op"] for o in r["operations"]] == list(ORDER)
    for i, col, msg in [
        (0, 17, "handle"),
        (0, 16, "grip"),
        (1, 21, "snap"),
        (2, 20, "seal"),
        (5, 18, "release"),
    ]:
        f = frames[i].copy()
        f[:, col] = 0
        assert msg in trace(r["operations"][i], f)


@pytest.mark.parametrize("task", utility.TASKS)
def test_exact_same_tool_frame(task):
    m, _ = utility.tools(task)
    src = cell_model("ep15", (1, 2), (0, 0))
    for name in ("stem", "palm", "beak", "padL", "padR", "toeL", "toeR"):
        for attr in ("pos", "size", "quat"):
            assert np.array_equal(
                getattr(m.geom(name), attr), getattr(src.geom(name), attr)
            )
    r, _ = utility.run(task)
    assert r["reason"] == "ok"


def test_all_vertical_approaches():
    by = list(survey())
    assert len(by) == 360
    assert all(r["clear"] == (r["layout"] == "pitch") for r in by)


@pytest.mark.parametrize("fault", FAULTS)
def test_no_false_completion(fault):
    r, _, _ = probe((DEV, "ep15", "middle", fault, SPEC["loads"]["nominal"]))
    assert r["checks"] == []
    assert r["operations"][-1]["reason"] == FAULTS[fault]
