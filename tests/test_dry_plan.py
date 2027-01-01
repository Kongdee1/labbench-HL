import json

import pytest
from experiments.mobile_order.__main__ import EXAMPLE, simulate, validate


def test_dry_graph_and_alternative_site():
    job = json.loads(EXAMPLE.read_text())
    control = simulate(job)
    run = simulate(job, ["D01"])
    assert control["completed"] and "D01" in control["route"]
    assert run["completed"] and run["owner"] == job["source"]
    assert run["route"][-2:] == ["D02", "S07"]
    assert len(run["results"]) == 3 and run["results"][-1].endswith("/read")
    assert sum(cmd[0] == "DEV01" for cmd, _ in run["trace"]) == 3
    abort = simulate(job, ["D01", "D02"])
    assert not abort["completed"] and abort["trace"][-1][0] == ["ERR01"]


def test_no_hidden_dependency_or_unapproved_service():
    job = json.loads(EXAMPLE.read_text())
    for dep in ["read", "unknown"]:
        job["needs"]["image"] = [dep]
        with pytest.raises(ValueError):
            validate(job)
    job["needs"]["image"] = []
    job["needs"]["unknown"] = []
    with pytest.raises(ValueError):
        validate(job)


def test_delay_diagnostic_matches_published_boundary():
    from experiments.mobile_order.release_probe import probe

    rows = list(probe())
    assert rows == json.loads(EXAMPLE.with_name("release_probe.json").read_text())
    assert all(r["completed"] for r in rows[:6])
    assert all(not r["completed"] and not r["posted"] for r in rows[6:])
    assert all(r["starts"] == r["unique"] for r in rows)
