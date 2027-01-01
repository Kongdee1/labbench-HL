"""Post-run replay of ownership, physical return, identity and frozen H1 results."""

from contextlib import closing
import json
import sqlite3

from ..v1 import audit as h1
from ..v1.ports import digest, result_key
from ...capabilities.v2.station import fingerprint

FAIL = {
    "blackout": "acceptance",
    "wrong_seat": "seat_identity",
    "wrong_run": "DEV02",
    "wrong_file": "wire_digest",
    "wrong_values": "wire_digest",
    "wrong_permit": "stale_permission",
    "wrong_ack": "ack_key",
}
MARK = {
    "blackout": "unconfirmed",
    "wrong_seat": "foreign_seat",
    "wrong_run": "foreign_completion",
    "wrong_file": "wrong_file",
    "wrong_values": "wrong_values",
    "wrong_permit": "foreign_permit",
    "wrong_ack": "foreign_ack",
    "post_lost": "later_closed",
    "stale": "fenced",
}


def baseline(data):
    r = data["row"]
    return dict(
        order=r["order"],
        item=r["item"],
        stop=r["stop"],
        closed=r["closed"],
        trace=r["trace_sha"],
        ticks=max(e.get("tick", 0) for e in data["timeline"]),
        captured=data["captured"],
        received=data["received"],
        error=r["error_ul"],
        mae=r["corrected_mae"],
    )


def review(jobs, controls):
    board = jobs[0].board
    problems = []
    rows = []

    def test(condition, what):
        if not condition:
            problems.append(what)

    def count(db, table):
        with closing(
            sqlite3.connect(
                (board.path / (db + ".sqlite")).resolve().as_uri() + "?mode=ro",
                uri=True,
            )
        ) as conn:
            return conn.execute("SELECT count(*) FROM " + table).fetchone()[0]

    test(
        len(jobs) == len(controls) == len({j.mobile.item for j in jobs}),
        "duplicate_sample",
    )
    # Independent logical clock from the unchanged controller's last pre-seat check.
    queue = []
    for j in jobs:
        pre = [
            e["clock"] for b in j.benches.values() if b.job != "room" for e in b.trace
        ]
        if j.ready is not None:
            test(pre and max(pre) == j.ready, "ready")
            queue.append((j.ready, j.index))
    history = []
    clock = 0
    held = False
    rank = 0
    for ready, index in sorted(queue):
        j = jobs[index]
        if held:
            test(
                j.stop == "blocked"
                and j.grant is None
                and not j.token
                and j.until == clock,
                "overtake",
            )
            continue
        rank += 1
        expected = max(clock, ready)
        token = (rank, j.mobile.order, j.mobile.item)
        test(j.grant == expected and j.token == token, "fifo")
        history.append(["grant", index, expected, *token])
        returned = next(
            (e["tick"] for e in j.timeline if e.get("code") == "LOG01" and e["ok"]),
            None,
        )
        held = returned is None
        clock = expected + (j.mobile.tick if held else returned) - ready
        history.append(["hold" if held else "release", index, clock, *token])
        test(
            j.until == clock and (held or j.mobile.state["slots"]["reader"] == "empty"),
            "custody",
        )
    test(history == board.history, "exclusive")
    wanted = (*history[-1][3:], "held") if held else (rank, "", "", "free")
    test(board.lease.read() == wanted, "final_lease")
    test(board.scene == "clean" or rank >= 2, "injection_missed")
    captures = posted = 0
    for j, base in zip(jobs, controls, strict=True):
        m = j.mobile
        local, device, received = h1.ledger(j)
        trace = fingerprint([j.timeline, {k: b.trace for k, b in j.benches.items()}])
        calls = j.link.events
        grant = j.grant
        epoch = j.token[0] if j.token else 0
        scene = board.scene if epoch == 2 else "clean"
        blocked = j.stop == "blocked"
        test(
            j.challenge == scene
            and m.item == base["item"] == local["item"]
            and m.order == base["order"],
            "identity",
        )
        test(
            j.stop == ("blocked" if blocked else FAIL.get(scene, base["stop"])),
            "outcome",
        )
        test(calls.count("start") == int(bool(device)), "starts")
        if device:
            captures += 1
            raw = device["raw"]
            packet = json.loads(raw)
            test(
                raw == base["captured"]
                and (packet["order"], packet["item"], packet["run"])
                == (m.order, m.item, device["run"]),
                "wrong_capture",
            )
            if j.link.acquisition:
                test(j.link.acquisition == digest(raw), "acquisition")
        if local["raw"]:
            test(
                device
                and local["raw"] == device["raw"]
                and local["token"] == result_key(local["raw"])
                and local["sha"] == digest(local["raw"]),
                "attachment",
            )
        if received:
            posted += 1
            test(
                received["raw"] == base["received"]
                and result_key(received["raw"]) == local["token"],
                "wrong_recipient",
            )
        if local["closed"]:
            test(
                local["returned"] == m.item
                and received
                and local["receipt"] == "receipt-" + digest(local["token"])
                and local["raw"] == received["raw"]
                and not j.stop,
                "proof",
            )
        else:
            test(
                m.state["inhibited"]
                and m.state["braked"]
                and "closed" not in m.state
                and not local["receipt"],
                "stop",
            )
        if blocked:
            test(
                held
                and not calls
                and not device
                and not received
                and m.state["slots"]["nest"] == m.item
                and not local["raw"]
                and j.ready is not None,
                "queue_leak",
            )
        elif scene in FAIL:
            test(not local["closed"] and not local["receipt"], "unexpected_post")
            if scene == "wrong_ack":
                test(received and local["returned"] == m.item and not held, "ack_mix")
            else:
                test(
                    held
                    and not received
                    and not local["returned"]
                    and m.state["slots"]["reader"] == m.item
                    and bool(device) == (scene != "wrong_seat"),
                    "unsafe_retrieval",
                )
        else:
            original = h1.check(j)
            test(original["ok"], "H1:" + ",".join(original["issues"]))
            r = h1.record(j, original)
            test(
                r["error_ul"] == base["error"]
                and r["corrected_mae"] == base["mae"]
                and r["closed"] == base["closed"],
                "paired",
            )
            if scene == "clean":
                test(trace == base["trace"] and m.tick == base["ticks"], "H1_trace")
        if scene in MARK:
            test(MARK[scene] in calls, "missing_injection")
        if scene in ("after_seat", "after_start", "after_complete", "before_permit"):
            test(
                [c for c in calls if c in ("disconnect", "connected", "lookup")]
                == ["disconnect", "connected", "lookup"],
                "reconnect",
            )
        if scene == "post_lost":
            test(
                [
                    e["event"]
                    for e in j.timeline
                    if e["event"] in ("lost", "lookup", "posted")
                ]
                == ["lost", "lookup"],
                "post_replay",
            )
        rows.append(
            dict(
                **j.settings,
                line=j.index,
                order=m.order,
                item=m.item,
                epoch=epoch,
                ready=j.ready,
                grant=grant,
                until=j.until,
                wait=grant - j.ready if grant is not None else None,
                local_ticks=m.tick,
                baseline_ticks=base["ticks"],
                baseline_stop=base["stop"],
                baseline_closed=base["closed"],
                stop=j.stop,
                closed=bool(local["closed"]),
                returned=bool(local["returned"]),
                starts=calls.count("start"),
                run=device.get("run"),
                sha=local["sha"],
                receipt=local["receipt"],
                trace=trace,
                baseline_trace=base["trace"],
                calls=" ".join(calls),
            )
        )
    test(
        (count("rack", "runs"), count("spool", "spool"), count("receiver", "records"))
        == (captures, len(jobs), posted),
        "extra_record",
    )
    peak = max(
        (
            sum(
                1
                for r in rows
                if r["ready"] is not None
                and r["ready"] <= time
                and (r["grant"] is None or r["grant"] > time)
            )
            for time, _ in queue
        ),
        default=0,
    )
    return dict(
        scene=board.scene,
        ok=not problems,
        issues=problems,
        history=board.history,
        peak=peak,
        serial=sum(x["ticks"] for x in controls),
        makespan=max(r["local_ticks"] + (r["wait"] or 0) for r in rows),
        rows=rows,
    )
