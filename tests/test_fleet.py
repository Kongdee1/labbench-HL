from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import numpy as np
import pytest

from experiments.mobile_order.v2.plant import Stop
from experiments.mobile_order.v3 import fleet, traffic, stock, compensate, volume


def test_arms_are_wider_than_chassis():
    a = traffic.sweep((0, 0), (0, 0))
    b = traffic.sweep((1, 0), (1, 0))
    assert traffic.conflict(a, b)
    assert fleet.separation(np.array([[[0, 0], [1, 0], [2, 0]]]))[0] == 0
    arbiter = traffic.Arbiter([[2], [0], [0]], [0, 0, 0], True)
    arbiter.admit(0)
    assert list(arbiter.active) == [0]
    with pytest.raises(ValueError, match="off route"):
        arbiter.refresh([float("nan"), 0, 0, 0, 0, 0])


@pytest.mark.parametrize("scene", fleet.SCENES)
def test_moving_carts(scene):
    r = fleet.run(77700, scene, True, True)
    assert r["issues"] == []
    assert r["min_mm"] >= 50 and r["slip_mm"] < 4
    assert r["stopped"] == (scene == "blocked")
    if scene == "pause":
        assert r["peak"] > 1
    if scene == "shared":
        assert len({e["slot"] for e in r["events"] if e["event"] == "dock"}) == 1


def test_refuse_early_and_mixed_cassettes(tmp_path):
    path = tmp_path / "exchange.db"
    assert stock.challenges(path)["lost_ack"] == "lookup"
    with pytest.raises(Stop, match="stock_empty"):
        stock.Magazine(path, 100).reserve("new")
    empty = tmp_path / "empty"
    stock.Magazine(empty, 0)
    with pytest.raises(Stop, match="stock_empty"):
        stock.Magazine(empty, 1).reserve("x")
    m = stock.Magazine(tmp_path / "active", 3)
    sync = Barrier(4)

    def claim(i):
        sync.wait()
        try:
            return m.reserve(str(i))
        except Stop as e:
            assert str(e) == "exchange_pending"

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert len([r for r in pool.map(claim, range(4)) if r]) == 1


def test_volume_boundary():
    for slope in (0, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="invalid channel"):
            compensate.correction(slope, 0.6, [0.35] * 4, (0.08, 4.5, 0.2))
    with volume.feedback([0.08, 4.5, 0.2]) as step:
        assert "stop" in step(
            "compensate", dict(response=0.6, relaxation=[0.4, 0.5, 0.6])
        )
        with pytest.raises(ValueError, match="curve"):
            step("compensate", dict(response=0.6, relaxation=[0.35] * 4))
    assert all(
        r["scale_off"] and r["ok"] for r in volume.batch([0.08, 4.5, 0.2], 78881, 2)
    )
