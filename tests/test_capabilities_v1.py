"""Regression and cross-process data boundary tests for the C1 study."""

import inspect
import json
import gzip
from collections import Counter
import pytest

from experiments.capabilities.v1 import flows
from experiments.capabilities.v1.cases import samples
from experiments.capabilities.v1.judges import AUDIT
from experiments.capabilities.v1.study import (
    HERE,
    CANDIDATES,
    catalog,
    channel,
    score,
    logs,
    read,
    sha,
    MODES,
)
from policies.capabilities_v1.worker import ACTIONS


@pytest.fixture(scope="module")
def fixtures():
    return samples(31000)


@pytest.fixture(scope="module")
def step():
    with channel(CANDIDATES["c7"]) as worker:
        yield worker


def test_inventory(fixtures):
    assert len(fixtures) == 97 and list(fixtures) == list(catalog())
    assert not set(AUDIT) & set(ACTIONS)
    assert set(AUDIT) == {"MIX06", "VOL07"}
    for key, fn in (ACTIONS | AUDIT).items():
        assert (
            set(inspect.signature(fn).parameters) - {"params"}
            == fixtures[key].obs.keys()
        )


def test_back_edges_and_tools(step, fixtures):
    assert all(len(row) == 6 for row in fixtures["PLAN04"].obs["tools"])
    assert step("PLAN05", fixtures["PLAN05"].input("fault")) == {"stop": "cycle"}
    assert step("PLAN05", {**fixtures["PLAN05"].obs, "deadline": 1}) == {
        "stop": "deadline"
    }


def test_delayed_authorization(step):
    for mode, expected in [("normal", ""), ("slow", "DEV03")]:
        row = flows.execute(step, 31000, "order", mode)
        decision = next(r for r in row["trace"] if r["id"] == "DEV03")
        assert row["stop"] == expected
        assert sum(frame[1] for frame in decision["inputs"]["frames"]) == 1
        if mode == "normal":
            assert decision["out"]["value"] == 4


def test_real_rejections_only(fixtures):
    for mode in MODES:
        assert not score(fixtures["PICK01"], mode, {"error": "TypeError"})["ok"]
    assert not score(fixtures["PICK01"], "fault", {"stop": "schema"})["ok"]


def test_volume_boundaries(step, fixtures):
    for code in ("VOL01", "VOL02", "VOL03", "VOL04", "VOL05", "VOL06"):
        obs = fixtures[code].obs
        assert step(code, {**obs, "mass_mg": 42}) == {"stop": "schema"}
    curve = fixtures["VOL06"].obs["curve"]
    assert step(
        "VOL06", {**fixtures["VOL06"].obs, "curve": {**curve, "scale_mg": 20}}
    ) == {"stop": "forbidden"}
    assert step("VOL07", {**fixtures["VOL07"].obs, "in_flight_ul": 1}) == {
        "stop": "violation"
    }
    assert step("VOL07", {**fixtures["VOL07"].obs, "debited_ul": 1}) == {
        "stop": "unbalanced"
    }
    assert step("VOL07", {**fixtures["VOL07"].obs, "actual": "elsewhere"}) == {
        "stop": "misroute"
    }
    assert step("VOL01", {**fixtures["VOL01"].obs, "tolerance": -0.1}) == {
        "stop": "volume"
    }


def test_no_shared_scale_history(step, fixtures):
    obs = fixtures["VOL06"].obs
    before = step("VOL06", obs)
    for mass in (10, 100, 1000):
        step("MASS02", {**fixtures["MASS02"].obs, "series": [mass] * 4})
        assert before == step("VOL06", obs)


def test_no_hidden_repeat(step):
    log = flows.execute(step, 31000, "order", "retry")
    assert not log["stop"]
    for action in ("DEV01", "LOG03"):
        assert [e["out"]["value"] for e in log["trace"] if e["id"] == action] == [1, 0]
    assert Counter(e["id"] for e in log["trace"])["LOG04"] == 1


def test_every_required_field(step, fixtures):
    for code, c in fixtures.items():
        for field in c.obs:
            obs = {k: v for k, v in c.obs.items() if k != field}
            assert step(code, obs) == {"stop": "schema"}, (code, field)


def test_invalid_run_retained():
    folder = HERE / "invalid-fc48baf"
    for name, info in read(folder / "report.json")["versions"].items():
        raw = gzip.decompress((folder / f"{name}.jsonl.gz").read_bytes())
        assert sha(raw) == info["sha256"]
        old = [json.loads(line) for line in raw.splitlines()]

        def unchanged(rows):
            return [r for r in rows if r["id"] not in ("PLAN04", "PLAN05")]

        assert unchanged(old) == unchanged(logs("development", name))


def test_client_handles_explicit_inputs(monkeypatch, capsys, tmp_path):
    from experiments.capabilities.__main__ import main, decode
    import sys

    monkeypatch.setattr(sys, "argv", ["capabilities", "NAV05", "--template"])
    assert main() == 0
    obs = decode(capsys.readouterr().out)
    obs["obstacles"] = [[50, 0, 3]]
    filename = tmp_path / "observation.json"
    filename.write_text(json.dumps(obs))
    monkeypatch.setattr(
        sys, "argv", ["capabilities", "NAV05", "--input", str(filename)]
    )
    assert main() == 1
    assert json.loads(capsys.readouterr().out)["result"]["stop"] == "clearance"
    for bad in ['{"a":1,"a":2}', '{"a":NaN}', "[]"]:
        with pytest.raises(ValueError):
            decode(bad)
    monkeypatch.setattr(sys, "argv", ["capabilities", "VOL07"])
    with pytest.raises(SystemExit):
        main()
    monkeypatch.setattr(sys, "argv", ["capabilities", "VOL07", "--audit"])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["scope"] == "audit"


def test_each_action_replays_all_conditions(fixtures, step):
    for key, c in fixtures.items():
        for mode in MODES:
            assert score(c, mode, step(key, c.input(mode)))["ok"], (key, mode)
