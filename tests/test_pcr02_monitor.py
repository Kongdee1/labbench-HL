import mujoco as mj
import pytest
from experiments.pcr.v2.cell import perturb
from experiments.pcr.v2.substeps.monitor import MonitoredCell
from experiments.pcr.v2.audit import trace
import numpy as np


def test_read_only_transient_latch():
    c = MonitoredCell("ep15", perturb(6298424917, "ep15"))
    track = []
    for _ in c.run("place", "offset", track):
        assert mj.get_mjcb_control() is None
    assert c.first == dict(tick=819, substep=2, pair="targetR/taper")
    assert c.last["reason"] == "interference"
    assert not trace(c.last, np.array(track))
    assert mj.get_mjcb_control() is None


def test_callback_cleanup():
    c = MonitoredCell("pcr200", perturb(91700, "pcr200"))
    with pytest.raises(ValueError, match="predecessor"):
        next(c.run("open"))
    assert mj.get_mjcb_control() is None

    def in_use(m, d):
        pass

    mj.set_mjcb_control(in_use)
    try:
        with pytest.raises(RuntimeError, match="busy"):
            next(c.run("place"))
        assert mj.get_mjcb_control() is in_use
    finally:
        mj.set_mjcb_control(None)
