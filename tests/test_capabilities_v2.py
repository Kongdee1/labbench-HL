"""C2 cross-action invariants. Public development starts only."""

import json
import sqlite3
import pytest
from experiments.capabilities.v2 import journal
from experiments.capabilities.v2.station import HERE, channel, wire
from experiments.capabilities.v2.jobs import DOMAINS, ACTIONS, execute, record


@pytest.fixture(scope="module")
def step():
    with channel("combined") as submit:
        yield submit


@pytest.mark.parametrize("name", DOMAINS)
def test_original_events_are_immutable(step, name):
    written = []
    row = execute(step, name, 42000, sink=lambda e: written.append(wire(e)))
    assert row["outcome"] == "complete"
    assert [wire(e) for e in row["trace"]] == written
    assert {e["id"] for e in row["trace"]} == set(DOMAINS[name])
    assert all(a["clock"] < b["clock"] for a, b in zip(row["trace"], row["trace"][1:]))


def test_stations_and_receipts(step):
    job = execute(step, "room", 42001, release=6)
    assert job["outcome"] == "complete"
    assert job["state"]["queries"] == [1, 3, 4, 6]
    assert job["state"]["commands"] == 1
    trace = job["trace"]
    handoffs = [e for e in trace if e["id"] == "PICK06"]
    assert len(handoffs) == 4
    for event in handoffs:
        readings = event["inputs"]
        assert readings["spots"][readings["to_slot"]] == readings["item"]
        assert readings["spots"][readings["from_slot"]] == "empty"
    assert [e["out"]["value"] for e in trace if e["id"] == "LOG03"] == [1, 0]
    for rel in [7, 100]:
        pending = execute(step, "room", 42000, release=rel)
        assert pending["stop"] == "DEV03" and "closed" not in pending["state"]
        assert (
            "released" not in pending["state"]
            and pending["state"]["slots"]["reader"] != "empty"
        )


def test_quantity_and_disposal(step):
    state = execute(step, "volume", 42000, target=420, multiplier=2)["state"]
    assert not state["balance_connected"] and state["flight_ul"] == 0
    assert abs(state["error_ul"]) <= 2
    assert state["receiver_ul"] - 25 == pytest.approx(
        750 - state["source_ul"] - state["retained_ul"]
    )
    failed = execute(step, "volume", 42000, fault="TIP04")
    assert failed["state"]["receiver_ul"] > 25 and not failed["state"]["bin"]
    assert failed["stop"] == "TIP04" and "error_ul" not in failed["state"]
    assert execute(step, "volume", 42000, fault="VOL07")["state"]["wrong_ul"] > 0


def test_action_level_injections(step):
    assert len(ACTIONS) == sum(map(len, DOMAINS.values())) == 97
    for key, job in ACTIONS.items():
        for kind in ["fault", "missing"]:
            row = execute(step, job, 42000, **{kind: key})
            assert record(row, key, kind)["ok"], (key, kind, row["stop"])
            assert row["state"]["inhibited"]
            assert row["trace"][-1]["out"].keys() == {"stop"}


def test_recovery_never_reexecutes(step):
    row = execute(step, "recovery", 42000)
    state = row["state"]
    assert state["queue"] == ["review"]
    assert not state["reissued"] and state["failed"] == ["gate"]
    assert [e["out"]["value"] for e in row["trace"] if e["id"] == "ERR03"] == [1, 0]
    assert execute(step, "recovery", 42000, fault="ERR06")["state"]["brake"]


def test_committed_order_integrity(tmp_path):
    path = tmp_path / "orders.sqlite"
    spec = dict(job="room", seed=42000)
    first = journal.persist(path, "job", "combined", spec)
    replay = journal.persist(path, "job", "combined", spec)
    assert replay["cached"] and first == {**replay, "cached": False}
    with pytest.raises(journal.Conflict):
        journal.persist(path, "job", "combined", {**spec, "seed": 42001})
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM events WHERE seq=3")
    with pytest.raises(journal.Conflict):
        journal.persist(path, "job", "combined", spec)


def test_interruption_no_retry(tmp_path, monkeypatch):
    path = tmp_path / "jobs.db"

    def interrupted(*args, **kwargs):
        kwargs["sink"]({"id": "NAV04", "index": 0})
        raise OSError("power loss")

    monkeypatch.setattr(journal, "execute", interrupted)
    spec = dict(job="room", seed=42000)
    with pytest.raises(OSError):
        journal.persist(path, "j", "combined", spec)
    second = journal.persist(path, "j", "combined", spec)
    assert (
        second["cached"]
        and second["reason"] == "interrupted"
        and len(second["trace"]) == 1
    )


def test_invalid_scope(step):
    with pytest.raises(ValueError):
        execute(step, "volume", 42000, fault="NAV05")
    with pytest.raises(ValueError):
        execute(step, "room", 42000, fault="ID01", missing="ID01")
    with pytest.raises(ValueError):
        execute(step, "room", 42000, target=100)


def test_new_carrier_keeps_obstructions():
    rows = json.loads((HERE / "carrier.json").read_text())["runs"]
    assert len(rows) == 54
    for r in rows:
        if r["mode"] == "block":
            assert not r["passed"] and r["stop"] == "jam"
        elif r["mode"] == "gust" and not r["added_kg"]:
            assert (
                r["stop"] == "end"
                and all(c[-1] for c in r["checks"])
                and r["events"]
                and not r["passed"]
            )
        else:
            assert r["passed"]


def test_lid_feasibility_and_force_limits():
    archive = json.loads((HERE / "covers.json").read_text())
    assert len(archive["rows"]) == 56 and archive["limit"] == 6
    profiles = {}
    for row in archive["rows"]:
        opening, seat = row["profile"]
        profiles.setdefault((opening, seat), set()).add(tuple(row["offset"]))
        assert row["peak"] < archive["limit"]
        result = row["outcome"]
        if opening > archive["limit"]:
            assert not row["passed"] and result["stop"] == "guard"
        elif seat > archive["limit"]:
            assert not row["passed"] and result["stop"] == "not_latched"
        else:
            assert row["passed"] and result["held"] and result["closed"]
    assert len(profiles) == 4 and all(len(v) == 14 for v in profiles.values())


def test_archived_order_summary():
    from experiments.capabilities.v2.run import export, frozen, logs, stats

    version = frozen()
    assert export(version) == (HERE / "coverage.csv").read_text()
    report = json.loads((HERE / "validation/report.json").read_text())
    for key, entry in report["versions"].items():
        rows = logs(key)
        assert stats(rows) == entry["metrics"]
        assert len({r["seed"] for r in rows}) == report["count"]
        for kind in ["fault", "missing"]:
            assert {r["expected"] for r in rows if r["mode"] == kind} == set(ACTIONS)


def test_first_observations_derive_from_recorded_jobs():
    import csv
    from experiments.capabilities.v2.measure import table

    text = table()
    assert text == (HERE / "measurements.csv").read_text()
    rows = {r["id"]: r for r in csv.DictReader(text.splitlines())}
    assert set(rows) == set(ACTIONS)
    assert rows["VOL06"]["metric"].endswith("（虚拟刻度）")
    assert rows["VOL07"]["metric"].endswith("µL")
    for key, row in rows.items():
        assert int(row["seeds"]) == 32
        assert int(row["n"]) == (128 if ACTIONS[key] == "volume" else 32)
        values = [float(row[k]) for k in ("min", "median", "p95", "max")]
        assert sorted(values) == values


def test_volumes_keep_unsuccessful_transfers():
    import csv
    from experiments.capabilities.v2.measure import volumes

    text = volumes()
    assert text == (HERE / "volumes.csv").read_text()
    rows = list(csv.DictReader(text.splitlines()))
    assert len(rows) == 16
    assert all(int(r["n"]) == 32 for r in rows)
    for name, expected in (("fixed", 78), ("combined", 128)):
        doubled = [r for r in rows if r["policy"] == name and r["mode"] == "double"]
        assert sum(int(r["passing"]) for r in doubled) == expected
