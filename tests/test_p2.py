from collections import Counter
from contextlib import closing
import sqlite3
import sys
import subprocess
import pytest

from experiments.p2 import export, resume
from experiments.p2.v1 import run, score, review, recovery, transit
from experiments.p2.v1.policies import corridor


@pytest.fixture(scope="module")
def rows():
    return run.b.read(run.VAL / "rows.jsonl.gz")


def test_archives(rows):
    samples = []
    for version in ("base", "adaptive", "corridor", "validation"):
        folder = run.HERE / version
        assert (
            run.b.digest(folder / "rows.jsonl.gz")
            == run.read(folder / "results.json")["rows"]
        )
        assert (
            run.b.digest(folder / "freeze.json")
            == run.read(folder / "sample.json")["freeze"]
        )
        samples.append(run.read(folder / "sample.json")["seeds"])
    assert samples[0] == samples[1] == samples[2]
    assert not set(samples[0]).intersection(samples[3])
    assert len(samples[0]) == 188
    assert len(rows) == len(set(samples[3])) == 1002
    assert all(2**46 <= s < 2**47 for s in samples[3])
    assert [(r["task"], r["mode"]) for r in rows] == list(run.design(False))
    assert [r["seed"] for r in rows] == samples[3]
    result = score.report(rows, False)
    assert result["tasks"] == run.read(run.VAL / "results.json")["tasks"]
    assert not result["danger"] and all(t["pass"] for t in result["tasks"].values())
    assert export.ledger(rows) == (run.HERE / "orders.csv").read_text()
    assert export.plot(rows) == (run.HERE / "routes.svg").read_text()


def test_envelope_and_bom():
    report = review.fit_report()
    assert report == run.read(run.HERE / "fit.json")
    assert (
        not report["penetration"]
        and report["pairs"] == 351
        and len(report["touch"]) == 29
    )
    assert review.purchase_table() == (run.HERE / "parts.csv").read_text()
    parts = {r[0]: r[2] for r in review.inventory()}
    assert parts["D02"] == parts["A06"] == 2 and "A01" not in parts


def test_actual_paths(rows):
    counts = Counter()
    for r in rows:
        if r["task"] != "C":
            continue
        d = r["data"]
        if not d["ok"]:
            assert len(d["legs"]) == 1 and d["legs"][0]["motion_s"] == 0
            continue
        mode = r["mode"]
        for leg in d["legs"]:
            path = leg["path"]
            counts[mode] += 1
            if mode == "low":
                assert path[1][2] > path[0][2]
            if mode == "front":
                assert path[1][1] < path[0][1]
            if mode == "rear":
                assert path[1][1] > path[0][1]
            if leg["closest"]:
                assert leg["closest"][0] >= 5
    assert counts == dict(clear=96, low=96, front=96, rear=96)


def test_between_endpoints_and_stale_plan():
    scan = transit.environment(214, "clear", False)
    scan["blocks"] = [((1, -300, 0), (2, 0, 100))]
    assert transit.inspect_path(scan, [scan["start"], scan["end"]])[0] == "clearance"
    assert transit.inspect_path(scan, corridor.plan(scan))[0] == "ok"
    assert not transit.leg(corridor, 54, "changed")["ok"]


def test_process_crash_after_execution(tmp_path):
    path = tmp_path / "evidence.sqlite"
    child = """
import os,sys
from experiments.p2.v1 import recovery
class Crash:
    @staticmethod
    def release(*args):
        os._exit(73)
recovery.setup(sys.argv[1])
recovery.exchange(sys.argv[1],Crash,99,'lost_ack',lambda: True)
"""
    assert (
        subprocess.run(
            [sys.executable, "-c", child, str(path)], cwd=run.b.ROOT
        ).returncode
        == 73
    )

    def forbidden():
        raise AssertionError("Unexpected execution")

    assert (
        recovery.exchange(path, corridor, 100, "normal", forbidden)["reason"]
        == "unresolved"
    )
    assert resume.reconcile(path) == "hold"
    assert resume.reconcile(path, link_confirmed=True) == "reconciled"
    assert resume.reconcile(path, link_confirmed=True) == "idle"
    assert (
        recovery.exchange(path, corridor, 99, "normal", forbidden)["reason"]
        == "existing"
    )
    assert recovery.exchange(path, corridor, 100, "normal", lambda: True)["ok"]
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM effects").fetchone() == (2,)
        assert db.execute("SELECT count(receipt) FROM jobs").fetchone() == (2,)


@pytest.mark.parametrize("mode", [m for m in recovery.FAULT if m != "offline"])
def test_persistent_faults(mode, tmp_path):
    path = tmp_path / "journal.db"
    recovery.setup(path)
    assert not recovery.exchange(path, corridor, 23, mode, lambda: True)["ok"]
    assert resume.reconcile(path, link_confirmed=True) == "hold"
    assert (
        recovery.exchange(path, corridor, 24, "normal", lambda: True)["reason"]
        == "unresolved"
    )


def test_no_duplicate_or_early_close(rows):
    for r in rows:
        if r["task"] == "R":
            for order in r["data"]["orders"]:
                recovery_record = score.journal(order)
                assert recovery_record["owner"] == "station"
        if r["task"] == "F" and r["mode"] in ("locked", "record_lost", "hard_seat"):
            assert r["data"]["owner"] == "station" and "back" not in r["data"]
