import pytest
from experiments.device_handoff.v1.measurement import Rejected
from experiments.device_handoff.v2 import study as h2
from experiments.device_handoff.v3.routing import workers, EXTRA
from experiments.device_handoff.v3.judge import review


def test_failover_and_preservation(tmp_path):
    orders = h2.work(78124, True)
    with h2.workers() as (run, step):
        refs = h2.control(step, orders)
        prior = h2.review(run(tmp_path / "ref", orders, "blackout"), refs)
        prior["group"] = "fresh"
        assert prior["ok"]
    with workers() as (play, _):
        for scenario, n in zip(EXTRA, (3, 1, 1, 1, 2, 3, 2), strict=True):
            k = 2 if scenario == "third" else 1
            jobs = play(tmp_path / scenario, orders, k, scenario)
            r = review(jobs, refs, prior, scenario, k)
            assert not r["issues"], r["issues"]
            assert sum(x["closed"] for x in r["rows"]) == n
            assert sum(j.link.events.count("start") for j in jobs) <= 4
            a, b = jobs[0].board.slots[:2]
            with pytest.raises(Rejected, match="occupied"):
                a.lease.claim("other", "new")
            with pytest.raises(Rejected, match="wrong_route"):
                b.request(a.lease.read()[:3], "lookup", a.lease.read()[1] + "-read")
            jobs[0].board.history.pop()
            assert "history" in review(jobs, refs, prior, scenario, k)["issues"]


def test_refuse_duplicate(tmp_path):
    o = h2.work(78000, False)[0]
    with workers() as (play, _):
        with pytest.raises(ValueError, match="ambiguous"):
            play(tmp_path / "bad", [o, o])
