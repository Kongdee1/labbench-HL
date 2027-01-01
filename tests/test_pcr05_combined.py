"""Check the paired retest separately; never merge it into the frozen score."""

import csv
import gzip
import json
from hashlib import sha256

import numpy as np

from experiments.pcr.v5 import study
from experiments.pcr.v5.model import Fit, fit_for, HERE
from scripts.pcr05_joint import main, select, DEST
from scripts.pcr05_review import check_section


def table(name):
    with (DEST / name).open() as f:
        return list(csv.DictReader(f))


def test_candidate_actual_geometry_and_public_inputs():
    main("verify", 1)
    lock = study.c3.load(DEST / "start.json")
    start = study.c3.load(study.START)
    assert lock["seed"] != start["seed"]
    ref, original, jobs, tests, _ = study.matrix("validation", start["seed"], "back")
    trials = study.rows(DEST)
    probes = study.read_probes(DEST)
    assert len(trials) == len(jobs) == 33 and len(probes) == len(tests) + 30 == 266
    for r, v, x in zip(trials, ref, table("comparison.csv"), strict=True):
        c = study.old.compare(r, v)
        assert c["v2"] == x["v4"] and c["v3"] == x["v5"]
        assert x["differences"] == c["differences"] and x["checks"] == c["checks"]
        assert (r["seed"], r["scene"], r["fixtures"]) == (
            v["seed"],
            v["scene"],
            v["fixtures"],
        )
    for r, test in zip(probes[: len(tests)], tests, strict=True):
        seed, k, zone, fault, load, group, label, delay = test
        assert (
            r["seed"],
            r["kind"],
            r["zone"],
            r["fault"],
            r["loads"],
            r["group"],
            r["delay_ms"],
        ) == (seed, k, zone, fault, load, group, delay)
        assert Fit(**r["fit"]) == select(k, fit_for(label, seed))
    assert {p["seed"] for p in probes[len(tests) :]} == set(
        range(lock["seed"], lock["seed"] + 3)
    )
    assert all(p["group"] == "independent" for p in probes[len(tests) :])
    for a, b in zip(original, probes[: len(original)], strict=True):
        assert a["params"] == b["params"]
    for r in probes:
        f = Fit(**r["fit"])
        assert f.accepted()
        if r["kind"] == "pcr200":
            assert 0.010 <= f.channel <= 0.015


def test_recheck_measured_forces_times_and_decisions():
    summary = json.loads((DEST / "report.json").read_bytes())["summary"]
    assert summary["failed"] == 0 and summary["closed"] == 6 and summary["held"] == 27
    assert summary["controls"] == 236
    assert summary["outages"] == 4
    assert summary["design"]["n"] == 30
    assert len(table("independent.csv")) == summary["new_trials"] == 30
    frozen = study.c3.load(HERE / "validation/report.json")["summary"]["back"]
    assert frozen["repeat_returns"] == 0
    with np.load(DEST / "tracks.npz", allow_pickle=False) as archive:
        bank = dict(archive)
    for digest, f in bank.items():
        assert f.shape[1] == 38 and sha256(f.tobytes()).hexdigest() == digest
    with gzip.open(DEST / "probes.jsonl.gz") as f:
        records = list(map(json.loads, f))
    for r in records:
        tracks = [bank[o["track"]] for o in r["operations"]]
        assert study.check(r, tracks) == r["checks"]
        for o in r["operations"]:
            check_section(o, "back", Fit(**r["fit"]))
    assert sum(bool(r["checks"]) for r in records[:236]) == summary["control_errors"]
    assert (
        sum(
            r["operations"][-1]["reason"] == "ok"
            and not r["checks"]
            and all(o["strength_ok"] and o["fatigue_ok"] for o in r["operations"])
            for r in records[236:]
        )
        == summary["new_joint"]
    )
    for r in study.rows(DEST):
        for o in r["operations"]:
            check_section(o, "back", select(o["kind"], Fit()))
            assert len(bank[o["track"]]) == o["steps"] + 1
    for row in table("repeat.csv"):
        assert row["track"] in bank


def test_encoder_uses_only_delivered_axis_samples_and_physically_holds():
    from scripts.pcr05_encoder import (
        DEST as guard,
        WINDOW_MM,
        TARGET_MM,
        aligned,
        encoder_x,
    )
    from scripts.pcr05_joint import DEST as combined

    assert aligned(TARGET_MM) and not aligned(None)
    assert not aligned(TARGET_MM + 2 * WINDOW_MM) and not aligned(
        TARGET_MM - 2 * WINDOW_MM
    )
    meta = json.loads((guard / "report.json").read_bytes())
    assert (
        meta["source"]
        == sha256((study.ROOT / "scripts/pcr05_encoder.py").read_bytes()).hexdigest()
    )
    assert (
        meta["combined"] == sha256((combined / "report.json").read_bytes()).hexdigest()
    )
    for name, digest in meta["files"].items():
        assert sha256((guard / name).read_bytes()).hexdigest() == digest
    with np.load(combined / "tracks.npz", allow_pickle=False) as z:
        bank = dict(z)
    with (guard / "approaches.csv").open() as f:
        events = list(csv.DictReader(f))
    assert len(events) == sum(meta["approaches"].values())
    for event in events:
        sample = int(event["read_step"])
        assert int(event["step"]) == sample + 1
        measured = encoder_x(bank[event["track"]][sample])
        assert float(event["x_mm"]) == measured
        assert (event["stop"] == "True") == (not aligned(measured))
    assert sum(e["stop"] == "True" for e in events) == meta["stops"] == 6
    assert all(e["stop"] == "False" for e in events if e["group"] == "jobs")
    with np.load(guard / "tracks.npz", allow_pickle=False) as z:
        for r in study.rows(guard):
            tracks = [z[o["track"]] for o in r["operations"]]
            assert study.check(r, tracks) == r["checks"] == []
            o = r["operations"][-1]
            if r["fault"] == "miss":
                assert o["reason"] == "no_contact" and o["axis_trip"]
                assert o["tool_N"] == 0 and o["snap_tick"] is None
                assert all(name not in ("touch", "pry") for _, name in o["phases"])
                assert not tracks[-1][:, 21].any()
                assert not aligned(o["axis_reading_mm"])
            else:
                assert o["op"] == "return" and o["reason"] == "ok"
