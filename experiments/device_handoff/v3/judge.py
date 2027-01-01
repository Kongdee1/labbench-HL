"""Independent reconstruction. Read all three stores and the durable per-reader leases."""

from contextlib import closing
import sqlite3
from ...capabilities.v2.station import fingerprint
from ..v1 import audit as h1
from ..v1.ports import result_key, digest
from ..v2.judge import FAIL, MARK
from .routing import EXTRA, SWITCH


def review(jobs, controls, previous, scene, spares):
    board = jobs[0].board
    errors, history, routes, rows = [], [], [], []

    def test(ok, name):
        if not ok:
            errors.append(name)

    def query(db, sql):
        path = (board.path / (db + ".sqlite")).resolve()
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
            return conn.execute(sql).fetchall()

    queue = []
    for j in jobs:
        if j.ready is not None:
            last = max(
                e["clock"]
                for b in j.benches.values()
                if b.job != "room"
                for e in b.trace
            )
            test(j.ready == last, "ready")
            queue.append((last, j.index))
    clock = station = epoch = 0
    expected = {}
    leases = [(0, "", "", "free") for _ in range(spares + 1)]
    if scene == "busy_b":
        leases[1] = (1, "previous", "other", "busy")
    for rank, (ready, index) in enumerate(sorted(queue), 1):
        job = jobs[index]
        if station == 1 and scene in ("offline_b", "busy_b"):
            history.append(["unavailable", "B", clock])
            station += 1
        if station > spares:
            test(job.until == max(clock, ready), "blocked_time")
            expected[index] = ("", "blocked")
            continue
        slot = "ABC"[station]
        fault = "clean"
        if rank == 2:
            fault = "blackout" if scene in EXTRA else scene
        if rank == 3:
            fault = {
                "third": "blackout",
                "blackout_b": "blackout",
                "restart_b": "after_start",
            }.get(scene, "clean")
        if rank == 4 and scene == "swap_b":
            fault = "wrong_values"
        expected[index] = (slot, fault)
        epoch += 1
        grant = max(ready, clock)
        token = (epoch, job.mobile.order, job.mobile.item)
        test(
            job.grant == grant and job.token == token and job.link.board.name == slot,
            "fifo",
        )
        history.append(["grant", slot, index, grant, *token])
        routes.append((slot, *token, grant))
        back = next(
            (e["tick"] for e in job.timeline if e.get("code") == "LOG01" and e["ok"]),
            None,
        )
        held = back is None
        clock = grant + (job.mobile.tick if held else back) - ready
        test(
            job.until == clock
            and (held or job.mobile.state["slots"]["reader"] == "empty"),
            "custody",
        )
        history.append(["hold" if held else "release", slot, index, clock, *token])
        leases[station] = (*token, "held") if held else (epoch, "", "", "free")
        if held:
            station += 1
            epoch = 0
            if station <= spares:
                clock += SWITCH
    test(history == board.history, "history")
    test(
        query(
            "rack", "SELECT slot,epoch,job,item,granted FROM routes ORDER BY slot,epoch"
        )
        == routes,
        "routes",
    )
    for slot, final in zip("ABC", leases):
        test(
            query(slot + "/lease", "SELECT epoch,owner,item,state FROM gate")
            == [final],
            "lease_" + slot,
        )
    test(len(jobs) == len({j.mobile.item for j in jobs}), "identity")
    test(scene == "clean" or len(queue) == 4, "not_exercised")
    for j, base, prior in zip(jobs, controls, previous["rows"], strict=True):
        m = j.mobile
        local, device, inbox = h1.ledger(j)
        actions = j.link.events
        trace = fingerprint([j.timeline, {k: b.trace for k, b in j.benches.items()}])
        slot, case = expected.get(j.index, ("", "clean"))
        blocked = case == "blocked"
        test(
            m.item == base["item"] == local["item"] == prior["item"]
            and m.order == base["order"] == prior["order"],
            "identity",
        )
        test(
            j.stop == ("blocked" if blocked else FAIL.get(case, base["stop"])),
            "outcome",
        )
        test(actions.count("start") == int(bool(device)), "starts")
        test(not device or device["raw"] == base["captured"], "capture")
        test(
            not local["raw"]
            or (
                device
                and local["raw"] == device["raw"]
                and local["token"] == result_key(local["raw"])
                and local["sha"] == digest(local["raw"])
            ),
            "spool",
        )
        test(
            not inbox
            or (
                inbox["raw"] == base["received"]
                and result_key(inbox["raw"]) == local["token"]
            ),
            "recipient",
        )
        if not slot:
            test(
                j.token is None
                and j.grant is None
                and not actions
                and not device
                and not inbox
                and not local["raw"],
                "leak",
            )
        if not local["closed"]:
            test(
                m.state["braked"]
                and m.state["inhibited"]
                and "closed" not in m.state
                and not local["receipt"],
                "stop",
            )
        else:
            test(
                inbox
                and inbox["raw"] == local["raw"]
                and local["returned"] == m.item
                and local["receipt"] == "receipt-" + digest(local["token"])
                and not j.stop,
                "closure",
            )
        if blocked:
            test(
                m.state["slots"]["nest"] == m.item and not local["returned"], "blocked"
            )
        elif case in FAIL:
            test(not local["closed"] and not local["receipt"], "unexpected_close")
            if case == "wrong_ack":
                test(inbox and local["returned"] == m.item, "wrong_ack")
            else:
                test(
                    not inbox
                    and not local["returned"]
                    and m.state["slots"]["reader"] == m.item
                    and bool(device) == (case != "wrong_seat"),
                    "quarantine",
                )
        else:
            audit = h1.check(j)
            row = h1.record(j, audit)
            test(
                audit["ok"]
                and row["closed"] == base["closed"]
                and row["error_ul"] == base["error"]
                and row["corrected_mae"] == base["mae"],
                "h1",
            )
            if case == "clean":
                test(trace == base["trace"] and m.tick == base["ticks"], "trace")
        if case in MARK:
            test(MARK[case] in actions, "fault_injection")
        if case in ("after_seat", "after_start", "after_complete", "before_permit"):
            test(
                [e for e in actions if e in ("disconnect", "connected", "lookup")]
                == ["disconnect", "connected", "lookup"],
                "reconnect",
            )
        if case == "post_lost":
            test(
                [
                    e["event"]
                    for e in j.timeline
                    if e["event"] in ("lost", "lookup", "posted")
                ]
                == ["lost", "lookup"],
                "post_lost",
            )
        if prior["stop"] != "blocked":
            test(
                j.stop == prior["stop"]
                and trace == prior["trace"]
                and prior["starts"] == actions.count("start"),
                "h2",
            )
        rows.append(
            dict(
                **j.settings,
                order=m.order,
                item=m.item,
                line=j.index,
                slot=slot,
                case=case,
                ready=j.ready,
                grant=j.grant,
                until=j.until,
                ticks=m.tick,
                wait=None if not slot else j.grant - j.ready,
                stop=j.stop,
                closed=bool(local["closed"]),
                h1_closed=base["closed"],
                h2_stop=prior["stop"],
                h2_closed=prior["closed"],
                starts=actions.count("start"),
                returned=local["returned"],
                receipt=local["receipt"],
                sha=local["sha"],
                run=device.get("run"),
                trace=trace,
                calls=" ".join(actions),
            )
        )
    for db, table, n in (
        ("rack", "runs", sum(r["starts"] for r in rows)),
        ("spool", "spool", len(rows)),
        ("receiver", "records", sum(bool(h1.ledger(j)[2]) for j in jobs)),
    ):
        test(query(db, "SELECT COUNT(*) FROM " + table) == [(n,)], "extra_" + db)
    makespan = max(max(r["until"] or 0, r["ticks"] + (r["wait"] or 0)) for r in rows)
    if previous["group"] == "regular":
        test(makespan == previous["makespan"], "makespan")
    return dict(
        scene=scene,
        spares=spares,
        width=len(jobs),
        issues=errors,
        history=history,
        rows=rows,
        makespan=makespan,
        h2_ticks=previous["makespan"],
    )
