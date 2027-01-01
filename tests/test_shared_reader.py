from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import pytest
from experiments.device_handoff.v1.measurement import Rejected
from experiments.device_handoff.v2.study import control, work, workers, SCENES, review
from experiments.device_handoff.v2.shared import Lease


def test_race_and_reopen(tmp_path):
    lease = Lease(tmp_path)
    go = Barrier(8)

    def compete(i):
        go.wait()
        try:
            return lease.claim(str(i), "sample")
        except Rejected:
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        got = [x for x in pool.map(compete, range(8)) if x]
    assert len(got) == 1
    lease.end(got[0], False)
    second = lease.claim("next", "new")
    with pytest.raises(Rejected):
        lease.end(got[0], False)
    lease.end(second, True)
    with pytest.raises(Rejected):
        Lease(tmp_path).claim("third", "other")


def test_batch_and_swaps(tmp_path):
    with workers() as (play, step):
        orders = work(65100, True)
        base = control(step, orders)
        for scene in SCENES:
            jobs = play(tmp_path / scene, orders, scene)
            record = review(jobs, base)
            assert record["ok"], (scene, record["issues"])
            assert record["peak"] == 3
            if scene == "clean":
                assert record["makespan"] < record["serial"]
                jobs[0].board.history.pop()
                assert not review(jobs, base)["ok"]
            if scene == "blackout":
                assert sum(j.stop == "blocked" for j in jobs) == 2
            if scene == "wrong_ack":
                assert sum(r["closed"] for r in record["rows"]) == 3
        with pytest.raises(ValueError, match="ambiguous"):
            play(tmp_path / "same", [orders[0]] * 2)


def test_local_fault_does_not_take_reader(tmp_path):
    orders = work(65300, False)[:3]
    orders[1]["fault"] = "unlocked"
    with workers() as (play, step):
        base = control(step, orders)
        batch = review(play(tmp_path / "three", orders), base)
    assert batch["ok"] and batch["rows"][1]["epoch"] == 0
    assert sum(r["closed"] for r in batch["rows"]) == 2
