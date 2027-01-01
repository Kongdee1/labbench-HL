import json
import pytest
from experiments.p0.diy import run, estimate, ledger, layout


def test_profile():
    result = estimate.calculate([700, 500, 240], [200, 200, 120])
    assert result["swept_mm"] == [1300, 1150, 1111]
    assert result["layout"]["side_reserve_mm"] == 56.5
    assert [a["rpm"] for a in result["axes"]] == [600, 600, 720]
    assert len(list(layout.shapes(0, 0, 122))) == 27
    for xyz, v in [
        ([700, 500, 240], [200, 200, 340]),
        ([700, 500, 300], [90] * 3),
        ([900, 500, 240], [80] * 3),
        ([500] * 3, [float("nan")] * 3),
    ]:
        with pytest.raises(ValueError):
            estimate.calculate(xyz, v)


def test_inhibit():
    good = dict(referenced=True, guarded=True, brake_ready=True)
    assert not run.inhibit(5, 5.1, **good)
    for key in good:
        assert run.inhibit(0, 0, **(good | {key: False}))
    for x, y in [(0, 0.21), (251, 251), (0, float("nan"))]:
        assert run.inhibit(x, y, **good)


def test_disjoint_archives():
    f = run.HERE / "validation"
    cases = json.loads((f / "sample.json").read_text())["cases"]
    old = json.loads(run.validate.PLAN.read_text())["cases"]
    assert len(cases) == len(old) == 911
    assert {r[1] for r in cases} & {r[1] for r in old} == {0}
    assert all(not r[1] or 2**42 <= r[1] < 2**43 for r in cases)
    rows = run.b.read(f / "rows.jsonl.gz")
    data = run.validate.verify(rows, cases)
    stored = json.loads((f / "results.json").read_text())
    assert all(data[k] == stored[k] for k in data)
    assert run.b.digest(f / "rows.jsonl.gz") == stored["rows"]
    assert ledger.table() == (run.HERE / "orders.csv").read_text()
