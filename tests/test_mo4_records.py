"""Read-only checks of the public MO4 evidence, independent of the viewer."""

import gzip
import json
import numpy as np
from experiments.mobile_order.v4 import study
from experiments.mobile_order.v4.judge import FIELDS, audit
from experiments.mobile_order.v2.scene import decode


def test_archived_mo4_traces_and_pairing():
    study.main("verify")
    for phase in study.PHASES:
        root = study.HERE / phase
        report = study.verify(phase)
        with gzip.open(root / "runs.jsonl.gz") as stream:
            rows = [json.loads(line) for line in stream]
        for row, (group, ref, args, clip) in zip(
            rows, study.suite(phase, report["start"]), strict=True
        ):
            assert row["kind"] == group and row["replay"] == clip
            assert not row["issues"] and not audit(row)
            if group == "fleet":
                assert (row["seed"], row["scene"]) == args
                for k in ("plans", "ready", "stopped"):
                    assert row[k] == ref[k]
                for name in ("pause", "hold", "resume"):
                    assert [e["cart"] for e in row["events"] if e["event"] == name] == [
                        e["cart"] for e in ref["events"] if e["event"] == name
                    ]
            else:
                assert (study.inputs(row), row["scene"], row["seed"]) == args
                for new, old in zip(row["rows"], ref["rows"], strict=True):
                    assert new["order"] == old["order"] and new["item"] == old["item"]
                    if group == "orders":
                        assert all(new[k] == old[k] for k in FIELDS)
                    if new["closed"]:
                        assert new["receiver_sha"] == old["sha"]
            if not clip:
                continue
            with np.load(root / (clip + ".npz"), allow_pickle=False) as saved:
                times = saved["t"]
                assert times[0] == 0 and times[-1] == row["steps"]
                assert set(e["t"] for e in row["events"]) <= set(times)
                assert 0 < np.diff(times).min() <= np.diff(times).max() <= 20
                q = saved["q"]
                assert q.shape == (len(times), 21 + 7 * len(row["layout"]))
                assert np.isfinite(q).all()
                if group == "room":
                    assert (q[:, [3, 10, 17]] > 0.32).all(axis=1).any()
                hits = [e for e in row["events"] if e["event"] == "scan"]
                for e, t, rgb in zip(hits, saved["stamps"], saved["rgb"], strict=True):
                    assert e["t"] == t and decode(rgb[40:200, 80:240])[0] == e["code"]
