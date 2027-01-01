import numpy as np
import pytest
from experiments.mobile_order.v2.plant import Mobile, Stop, decode
from experiments.mobile_order.v2.study import Mission, channel, dispatch, assess
from experiments.mobile_order.v2.volume import sample


def test_wrist_rgb_drives_station_and_item():
    p = Mobile(68100, "normal", True)
    try:
        p.nav("NAV01", "S101")
        p.nav("NAV02", p.station()[1] * 1000)
        assert p.identify("ID01") == "S101"
        assert p.identify("ID02") == p.item
        crop = p.images[-1][40:200, 80:240]
        assert decode(crop)[0] == p.item
        assert decode(np.zeros_like(crop)) is None
        with pytest.raises(Stop, match="limit"):
            p.move(gap=0.01)
        assert not p.d.eq_active.any()
    finally:
        p.close()


@pytest.mark.parametrize("mode", ["restart", "occluded", "missing_tip"])
def test_mission_record(mode):
    with dispatch() as cmd, channel([0.05, 0.86, 0.04]) as step:
        p = Mission(68100, mode, step, True)
        try:
            row = p.execute(cmd)
            assert not assess(p, row)
            if mode == "restart":
                assert len(row["moves"]) == 6 and row["closed"]
                assert row["holes"] == ["spent"] * 2 and len(set(row["bin"])) == 2
                assert row["starts"] == row["posted"]
                row["moves"].pop()
                assert "path" in assess(p, row)
            elif mode == "occluded":
                assert not row["moves"] and not row["starts"]
            else:
                assert row["holes"] == ["spent", "absent"] and not row["posted"]
            p.images[0][:] = 0
            assert "pixel_digest" in assess(p, row)
        finally:
            p.close()


def test_paired_controller_uses_same_calibration():
    with channel([0.08, 0.9, 0.04]) as old, channel([0.05, 0.86, 0.04]) as new:
        a = sample(old, 68102, 350, 2)
        b = sample(new, 68102, 350, 2)
        assert a["scale_off"] and b["scale_off"] and a["curve"] == b["curve"]
        assert a["factor"] != b["factor"]
