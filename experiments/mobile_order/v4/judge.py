"""Reconstruct identity, event order and station custody independently of scheduling."""

from contextlib import closing
import json
import sqlite3
from ...capabilities.v2.station import fingerprint
from ...device_handoff.v1.audit import check as h1_check, ledger
from ...device_handoff.v1.ports import digest, result_key
from ..v3.traffic import MAX_HOLD
from .model import DT

FIELDS = "order item slot ready grant until ticks stop closed starts returned receipt sha run trace calls".split()


def outcomes(result, jobs):
    rows = result["rows"] = []
    errors = result["issues"]
    grants = [e for e in result["events"] if e["event"] == "grant"]
    board = jobs[0].board
    for j in jobs:
        m = j.mobile
        if not j.done:
            errors.append("unfinished")
            continue
        local, capture, inbox = ledger(j)
        started = j.link.events.count("start")
        if local["item"] != m.item or started != int(bool(capture)):
            errors.append("identity_or_start")
        if capture:
            raw = json.loads(capture["raw"])
            if (raw["item"], raw["order"], raw["action"], raw["run"]) != (
                m.item,
                m.order,
                m.order + "-read",
                capture["run"],
            ):
                errors.append("misdirected")
        if local["raw"] and (
            local["raw"] != capture.get("raw")
            or digest(local["raw"]) != local["sha"]
            or result_key(local["raw"]) != local["token"]
        ):
            errors.append("spool")
        mismatch = bool(inbox) and inbox["raw"] != local["raw"]
        # H1 injects a conflicting pre-existing receiver record. Keep both
        # versions and require the original H1 audit to verify the refusal.
        if inbox and result_key(inbox["raw"]) != local["token"]:
            errors.append("receiver_key")
        if j.fault == "conflict" and j.token:
            if not mismatch or not h1_check(j)["ok"]:
                errors.append("conflict_not_preserved")
        elif mismatch:
            errors.append("receiver")
        if local["closed"]:
            if (
                not inbox
                or j.stop
                or local["returned"] != m.item
                or local["receipt"] != "receipt-" + digest(local["token"])
            ):
                errors.append("invalid_receipt")
        elif (
            not j.stop
            or local["receipt"]
            or not m.state["braked"]
            or not m.state["inhibited"]
        ):
            errors.append("invalid_stop")
        slot = j.link.board.name if j.token else ""
        rows.append(
            dict(
                **j.settings,
                line=j.index,
                order=m.order,
                item=m.item,
                slot=slot,
                ready=j.ready,
                grant=j.grant,
                until=j.until,
                ticks=m.tick,
                cart=j.assigned,
                load=j.load,
                stop=j.stop,
                closed=bool(local["closed"]),
                starts=started,
                returned=local["returned"],
                receipt=local["receipt"],
                sha=local["sha"],
                run=capture.get("run"),
                trace=fingerprint(
                    [j.timeline, {k: b.trace for k, b in j.benches.items()}]
                ),
                calls=" ".join(j.link.events),
                received=bool(inbox),
                receiver_conflict=mismatch,
                receiver_sha=digest(inbox["raw"]) if inbox else None,
            )
        )
    with closing(sqlite3.connect(board.path / "rack.sqlite")) as db:
        routes = db.execute(
            "SELECT slot,epoch,job,item FROM routes ORDER BY slot,epoch"
        ).fetchall()
        if routes != [(e["slot"], e["epoch"], e["order"], e["item"]) for e in grants]:
            errors.append("routes")
        if db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] != sum(
            r["starts"] for r in rows
        ):
            errors.append("unaccounted_run")
    result["leases"] = [list(s.lease.read()) for s in board.slots]
    result["history"] = board.history
    for e in grants:
        events = [t["event"] for t in result["events"] if t.get("order") == e["order"]]
        if "isolate" in events and result["leases"]["AB".index(e["slot"])] != [
            e["epoch"],
            e["order"],
            e["item"],
            "held",
        ]:
            errors.append("lease_escape")


def audit(r):
    issues = []

    def check(ok, reason):
        if not ok:
            issues.append(reason)

    events = r["events"]
    names = [e["event"] for e in events]

    def at(a):
        return [e for e in events if e["event"] == a]

    def before(*keys):
        return all(k in names for k in keys) and all(
            names.index(a) < names.index(b) for a, b in zip(keys, keys[1:])
        )

    check(
        [e["t"] for e in events] == sorted(e["t"] for e in events)
        and all(0 <= e["t"] <= r["steps"] for e in events),
        "chronology",
    )
    check(r["min_mm"] >= 50 and r["max_mm"] < 4 and r["offset_mm"] < 4, "geometry")
    owners = {}
    arms = {}
    moving = {}
    seats = [s for s, _ in r["layout"]]
    retired = set()
    released = set()
    for e in events:
        i, k, name = e["cart"], e.get("load"), e["event"]
        if name in ("depart", "withdraw"):
            check(i not in moving and i not in arms and i not in retired, "travel")
            moving[i] = e["slot"]
        if name in ("dock", "park"):
            check(moving.pop(i, None) == e["slot"], "arrival")
        if name == "reach":
            check(
                i not in moving
                and i not in arms
                and seats[k] == e["src"]
                and e["to"] not in seats,
                "pick",
            )
            if e["src"] in ("pad2", "pad3"):
                check(k in released, "early_pick")
            arms[i] = (k, e["to"], "reach")
        if name in ("grip", "lift", "land", "settled", "stow"):
            seq = ("reach", "grip", "lift", "land", "settled", "stow")
            load, to, prev = arms.get(i, (None, None, None))
            check((k, seq[seq.index(name) - 1]) == (load, prev), "arm_sequence")
            if name == "settled":
                check(e["to"] == to and e["mm"] < 4, "landing")
                seats[k] = to
            if name == "stow":
                arms.pop(i, None)
            else:
                arms[i] = (k, to, name)
        if name == "retired":
            retired.add(i)
        if name in ("grant", "seated", "start", "released", "isolate", "returned"):
            slot = e["slot"]
            binding = (e["order"], i, k)
            pad = "pad2" if slot == "A" else "pad3"
            if name == "grant":
                check(
                    slot not in owners and pad not in seats and i not in retired,
                    "double_lease",
                )
                owners[slot] = binding
                released.discard(k)
            check(owners.get(slot) == binding, "lease_owner")
            if name in ("seated", "start", "released", "isolate"):
                check(seats[k] == pad and i not in arms, "seat_identity")
            if name == "released":
                released.add(k)
            if name == "returned":
                check(k in released and seats[k] != pad, "premature_return")
                owners.pop(slot, None)
    check(seats == r["seats"] and not arms, "unsettled")
    if "plans" in r:
        if r["scene"] == "blocked":
            check(
                r["stopped"]
                and before("pause", "hold")
                and len(moving) == 1
                and at("hold")[0]["cart"] in moving,
                "isolation",
            )
        else:
            check(not moving and not owners and not r["stopped"], "incomplete")
            for i, plan in enumerate(r["plans"]):
                starts = [e for e in at("depart") if e["cart"] == i]
                check(
                    [e["slot"] for e in starts] == plan
                    and starts[0]["t"] >= r["ready"][i],
                    "route",
                )
                check(
                    sum(x["cart"] == i for x in r["moves"]) == len(plan),
                    "transfer_count",
                )
        if r["scene"] in ("pause", "blocked"):
            end = "hold" if r["stopped"] else "resume"
            check(
                len(at("pause")) == len(at(end)) == 1
                and at(end)[0]["t"] - at("pause")[0]["t"]
                == (MAX_HOLD if r["stopped"] else 600),
                "stop_line",
            )
        return issues
    check(not moving, "in_transit")
    check(
        [e["order"] for e in at("grant")] + [e["order"] for e in at("blocked")]
        == r["queue"],
        "queue",
    )
    for row in r["rows"]:
        seq = [e["event"] for e in events if e.get("order") == row["order"]]
        if row["receiver_conflict"]:
            check(
                row["fault"] == "conflict"
                and row["stop"] == "LOG03"
                and not row["closed"]
                and not row["receipt"]
                and row["receiver_sha"] != row["sha"],
                "conflicting_post",
            )
        elif row["received"]:
            check(row["receiver_sha"] == row["sha"], "post_digest")
        check(
            seq.count("start") == row["starts"] <= 1
            and ("closed" in seq) == row["closed"]
            and ("returned" in seq) == bool(row["returned"]),
            "provenance",
        )
        if row["slot"]:
            k = row["load"]
            check(("isolate" in seq) == (not row["returned"]), "quarantine")
            if row["returned"]:
                check(seats[k] == r["layout"][k][0], "wrong_return")
        else:
            check(not row["starts"] and not row["received"], "unassigned")
    if r["seed"] is not None:
        case = r["scene"]
        failed = case in ("no_reset", "no_clear", "wrong_box", "lost_ack")
        check(r["peak"] == 3 and r["overlap_s"] > 0, "simultaneous")
        check(
            before("offered", "clear", "takeover")
            == (case not in ("no_reset", "no_clear")),
            "clear_before_entry",
        )
        check(
            before("accepted", "received") == (not failed)
            and ("inhibit" in names) == failed,
            "box_gate",
        )
        check(seats[:2] == ["pad1" if failed else "nest1", "spent"], "inventory")
        check(
            len(at("scan")) == (2 if case in ("no_reset", "no_clear") else 3)
            and all(e["code"] == f'B{e["load"]+1:08x}' for e in at("scan")),
            "box_vision",
        )
        check(
            ("withdraw" in names) == (case in ("evac", "combined", "no_clear")),
            "service_drive",
        )
        if case in ("evac", "combined", "no_clear"):
            check(before("fault", "reset", "withdraw", "retired"), "withdraw_sequence")
        if case in ("no_reset", "no_clear"):
            check(not at("takeover") and not at("clear"), "unsafe_takeover")
        if failed:
            check(
                len(at("inhibit")) == 1
                and at("inhibit")[0]["reason"] == case
                and not at("received"),
                "inhibit",
            )
        if case == "restart":
            check(before("restart", "lookup", "released"), "restart")
        if case == "combined":
            check(
                before("blackout", "isolate", "received")
                and at("grant")[-1]["slot"] == "B",
                "standby",
            )
        if not failed:
            check(
                len(at("grant")) == 2
                and at("received")
                and at("grant")[1]["t"] > at("received")[0]["t"],
                "kit_before_restart",
            )
        check(
            len(at("closed")) == (1 if failed or case == "combined" else 2),
            "completion",
        )
    return issues


def compare(r, ref):
    r["issues"].extend(audit(r))
    if "plans" in r:
        if any(ref[k] != r[k] for k in ("plans", "ready", "stopped", "scene", "seed")):
            r["issues"].append("different_input")
        r["prior_seconds"] = ref["seconds"]
        r["prior_mm"] = ref["min_mm"]
        return
    r["group"] = ref["group"]
    r["batch"] = ref["batch"]
    r["prior_ticks"] = ref["makespan"]
    if len(r["rows"]) != len(ref["rows"]):
        r["issues"].append("incomplete_batch")
    originals = {item["line"]: item for item in ref["rows"]}
    for row in r["rows"]:
        base = originals[row["line"]]
        if row["order"] != base["order"] or row["item"] != base["item"]:
            r["issues"].append("different_order")
        row["prior_closed"] = base["closed"]
        row["prior_stop"] = base["stop"]
        row["prior_slot"] = base["slot"]
        if r["seed"] is None:
            r["issues"].extend("H3_" + k for k in FIELDS if row[k] != base[k])
        elif row["closed"] and any(
            row[k] != base[k] for k in ("sha", "receipt", "run", "returned")
        ):
            r["issues"].append("changed_result")
    if r["seed"] is None and r["history"] != ref["history"]:
        r["issues"].append("H3_schedule")
    r["closed"] = sum(row["closed"] for row in r["rows"])
    for label, on, end in (
        ("evac_s", "fault", "clear"),
        ("resume_s", "fault", "received"),
        ("finish_s", "fault", "closed"),
    ):
        t = {e["event"]: e["t"] for e in r["events"]}
        r[label] = (
            round((t[end] - t[on]) * DT, 3)
            if on in t and end in t and t[end] > t[on]
            else None
        )
