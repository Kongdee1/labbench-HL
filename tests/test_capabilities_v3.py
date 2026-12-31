"""C3 regression tests. Dynamic diagnostics use public development starts only."""

from collections import Counter
from copy import deepcopy
import gzip
import json
from math import dist
from itertools import pairwise
import subprocess
import sys
import pytest

from experiments.capabilities.v1.cases import samples
from experiments.capabilities.v1.study import score, MODES
from experiments.capabilities.v2.jobs import execute, DOMAINS, ACTIONS
from experiments.capabilities.v2.run import load
from experiments.capabilities.v3.channel import (
    HERE,
    ROOT,
    channel,
    checked_receipt,
    AUDIT,
)
from experiments.capabilities.v3.challenges import CHECKS, alter
from experiments.capabilities.v3.planning import compare
from experiments.capabilities.v3.trials import (
    anchors,
    summary,
    drift_table,
)
from experiments.capabilities.v3.run import (
    regressions,
    frozen,
    verified_report,
    csv_bytes,
    matrix,
)


@pytest.fixture(scope="module")
def versions():
    with channel(None) as c2, channel(frozen()) as c3:
        yield c2, c3


def test_per_occurrence_probe_control_and_veto(versions):
    c2, c3 = versions
    seen = Counter()
    assert set(CHECKS) == set(ACTIONS)
    for name in DOMAINS:
        baseline = execute(c2, name, 52000)
        before = deepcopy(baseline)
        current = execute(c3, name, 52000)
        assert baseline["outcome"] == current["outcome"] == "complete"
        assert [e["id"] for e in baseline["trace"]] == [
            e["id"] for e in current["trace"]
        ]
        for r in anchors(baseline, c2, c3):
            assert r["original"] != r["altered"]
            assert r["C3"]["control"] == r["C2"]["control"] == "accept"
            assert r["C3"]["changed"] == "stop" and r["C3"]["reason"]
            assert r["occurrence"] == seen[r["id"]] + 1
            seen[r["id"]] += 1
        assert before == baseline
    assert set(seen) == set(ACTIONS) and sum(seen.values()) == 165
    assert seen["PICK06"] == 4 and seen["CAL02"] == 5 and seen["LOG03"] == 2


def test_existing_stops_and_judges_unchanged(versions):
    c2, c3 = versions
    for key, case in samples(31001).items():
        for mode in MODES:
            observation = case.input(mode)
            old, new = c2(key, observation), c3(key, observation)
            assert score(case, mode, new)["ok"], (key, mode)
            if key in AUDIT or "stop" in old:
                assert old == new
            if key in AUDIT and mode == "normal":
                assert checked_receipt(key, observation) == old
    for job in ("volume", "granular"):
        for e in execute(c2, job, 52001)["trace"]:
            key = e["id"]
            if key in AUDIT:
                changed = alter(key, e["inputs"])
                assert c2(key, changed) == c3(key, changed)
                assert "stop" in checked_receipt(key, changed)


def test_empty_identifiers_and_malformed_readings(versions):
    _, step = versions
    cases = samples(31000)
    for key in ("TIP03", "TIP04", "VOL08", "VOL09", "DEV02", "DEV07"):
        x = deepcopy(cases[key].obs)
        if key == "TIP03":
            x.update(lot="empty", scan="empty")
        elif key == "TIP04":
            x.update(action="empty", receipt="empty")
        elif key.startswith("VOL"):
            ledger = x["targets" if key == "VOL08" else "sources"]
            ledger["empty"] = ledger.pop(x["events"][0][1])
            x["events"][0][1] = "empty"
        elif key == "DEV02":
            x["events"][0][4] = True
        else:
            x["raw"] = "{}"
        assert "stop" in step(key, x), key


def test_tool_paths_and_schedules(versions):
    pairs = iter(compare(52002, *versions))
    for _ in range(16):
        a, b = next(pairs), next(pairs)
        assert a["index"] == b["index"]
        assert a["seconds"] >= b["seconds"]
        assert a["switches"] >= b["switches"] == b["optimum"]
    assert next(pairs, None) is None


@pytest.mark.parametrize(
    "goal", [[0, 0], [5, 3], [125, 140], [204, 0], [450, 375], [900, 0], [920, 0]]
)
def test_navigation_horizon_and_segment_limit(versions, goal):
    c2, c3 = versions
    obs = dict(goal=goal, start=[0, 0], localization=True, clear=True, stowed=True)
    old = c2("NAV01", obs)
    new = c3("NAV01", obs)
    if dist(goal, [0, 0]) > 901:
        assert "stop" in new
        return
    path = new["change"]["path"]
    assert len(old["change"]["path"]) == len(path) <= 19
    assert all(dist(a, b) <= 50 + 1e-8 for a, b in pairwise(path))
    assert path[0] == obs["start"] and dist(path[-1], goal) <= min(1, old["value"])


def test_separate_compensation_and_scale(versions):
    _, step = versions
    normal = dict(response=0.48, relaxation=[0.35] * 5)
    for extra in ("scale", "mass_mg", "delivered_ul", "seed", "oracle"):
        assert step("compensate", {**normal, extra: 0}) == {"stop": "schema"}
    assert step("compensate", dict(response=0.5, relaxation=[0.3, 0.3, 0.7])) == {
        "stop": "unstable"
    }
    for m in (1, 2):
        for target in (150, 200, 350, 420):
            result = execute(step, "volume", 52000, target=target, multiplier=m)
            assert result["outcome"] == "complete"
            assert not result["state"]["balance_connected"]
            assert abs(result["state"]["error_ul"]) <= 2


@pytest.mark.parametrize("phase", ["development", "validation"])
def test_archive_recomputes_and_pairing_is_strict(phase):
    folder = HERE / phase
    report = (
        verified_report() if phase == "validation" else load(folder / "report.json")
    )
    logs = {
        k: [
            json.loads(line)
            for line in gzip.decompress(
                (folder / f"{k}.jsonl.gz").read_bytes()
            ).splitlines()
        ]
        for k in ("units", "orders", "checks", "plans", "drift")
    }
    assert report["scores"] == summary(logs)
    assert list(regressions(logs)) == load(folder / "exceptions.json")
    assert csv_bytes(matrix(logs)) == (folder / "actions.csv").read_bytes()
    assert csv_bytes(drift_table(logs)) == (folder / "volumes.csv").read_bytes()
    assert len(logs["orders"]) == report["count"] * 209 * 2
    logs["units"][0]["seed"] += 1
    with pytest.raises(ValueError, match="unpaired"):
        list(regressions(logs))


def test_probe_and_timeout_cli():
    cmd = [sys.executable, "-m", "experiments.capabilities.v3"]
    probe = subprocess.run(
        cmd + ["PICK06", "--probe"], cwd=ROOT, check=True, capture_output=True
    )
    examples = json.loads(probe.stdout)["examples"]
    assert len(examples) == 4
    assert all("change" in r["C2"] and "stop" in r["C3"] for r in examples)
    pending = subprocess.run(
        cmd + ["room", "--release", "7"], cwd=ROOT, capture_output=True
    )
    assert pending.returncode == 1 and b"DEV03" in pending.stdout
