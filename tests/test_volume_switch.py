from experiments.mobile_order.v3_1.study import batch, full, reference, eligible


def test_only_small_stable_signals():
    assert eligible(0.3, 0.05, 0.3)
    assert not eligible(0.301, 0.05, 0.3)
    assert not eligible(0.3, 0.051, 0.3)
    assert not eligible(0, 0, 0)


def test_online_choice_matches_independent_controller():
    base = reference(81000, 2)
    other = full(81000, 2)
    rows = batch(81000, 2, 0.5)
    assert {r["switched"] for r in rows} == {True, False}
    for b, c, a in zip(base, other, rows, strict=True):
        assert a["scale_off"] and a["curve"] == b["curve"] == c["curve"]
        assert a["error_ul"] == (c if a["switched"] else b)["error_ul"]
