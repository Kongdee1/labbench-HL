"""Post-run H1 judge. Only this side compares estimates to simulated truth."""

from contextlib import closing
from hashlib import sha256
import json
import sqlite3
from statistics import mean

from ...capabilities.v2.jobs import ACTIONS, DOMAINS, verify
from ...capabilities.v2.station import fingerprint


STOPS = {
    "wrong_site": "ID01",
    "unlocked": "DOCK05",
    "wrong_well": "VOL07",
    "uneven": "MIX06",
    "jam": "gate_jam",
    "gap": "DEV04",
    "spinning": "DEV05",
    "wrong_run": "DEV02",
    "missing_zone": "DEV07",
    "reference": "DEV08",
    "timeout": "DEV03",
    "conflict": "LOG03",
}
NORMAL = set(ACTIONS) - set(DOMAINS["recovery"])


def ledger(run):
    """Read original captures, spool and recipient independently of their APIs."""

    def query(name, sql, key):
        path = (run.store.path / (name + ".sqlite")).resolve()
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            result = db.execute(sql, (key,)).fetchone()
            return dict(result) if result else {}

    order = run.mobile.order
    local = query("spool", "SELECT * FROM spool WHERE job=?", order)
    device = query("rack", "SELECT * FROM runs WHERE action=?", order + "-read")
    received = query("receiver", "SELECT * FROM records WHERE token=?", local["token"])
    return local, json.loads(device["capture"]) if device else {}, received


def paired(run, raw):
    v = run.benches["volume"].state
    g = run.benches["granular"].state
    corrected = run.mobile.state["corrected"]
    delta = v["receiver_ul"] - v["start_ul"]
    zones = []
    for i, field in enumerate(g["field"]):
        key = f"{run.mobile.item}-{i}"
        y = raw["readings"][key]
        truth = delta * (1 + g["cup_mg"] * (field - 1) / 50) / 500
        zones.append(dict(zone=key, truth=truth, raw=y, corrected=corrected[key]))
    return zones


def check(run):
    s = run.mobile
    d = s.state
    log = run.timeline
    fault = run.settings["fault"]
    expected = STOPS.get(fault, "")
    local, device, received = ledger(run)
    names = [e["event"] for e in log]
    checks = [e for e in log if e["event"] == "check"]
    codes = [e["code"] for e in checks]
    unique = sorted(set(codes))
    failures = []

    def test(condition, label):
        if not condition:
            failures.append(label)

    test(run.stop == expected and bool(d["held"]) == bool(expected), "outcome")
    test(
        local["item"] == s.item
        and all(
            (b.item, b.order, b.lot) == (s.item, s.order, s.lot)
            for b in run.benches.values()
        ),
        "identity",
    )
    test(
        [e["seq"] for e in log] == list(range(len(log)))
        and all(a["tick"] < b["tick"] for a, b in zip(checks, checks[1:])),
        "clock",
    )
    for name, b in run.benches.items():
        seen = [
            (e["index"], e["code"], e["tick"], e["ok"])
            for e in checks
            if e["bench"] == name
        ]
        test(
            seen
            == [
                (i, e["id"], e["clock"], "change" in e["out"])
                for i, e in enumerate(b.trace)
            ],
            "trace:" + name,
        )
    test(
        names.count("start") == d.get("commands", 0) == int(bool(device))
        and names.count("accepted") == int(bool(device)),
        "once",
    )
    test(
        bool(local["closed"]) == bool(d.get("closed")) == ("closed" in names),
        "consistent_close",
    )
    test(names.count("closed") == int(not expected), "closure")
    if device:
        raw = json.loads(device["raw"])
        v = run.benches["volume"].state
        probe = run.benches["tooling"].state["wrist"]
        test(
            raw["item"] == v["well"] == s.item
            and raw["order"] == s.order
            and raw["run"] == device["run"] == d.get("run")
            and raw["action"] == s.order + "-read"
            and raw["carrier"] == s.unit
            and raw["device"] == "D01"
            and raw["reference"]["device"] == "R01"
            and raw["lot"] == s.lot
            and raw["probe"] == v["binding"][0] == probe
            and raw["calibration"] == v["curve"]["version"]
            and (raw["box"], raw["hole"]) == (v["box"], v["hole"]),
            "binding",
        )
        test(
            d["schedule"]["seat"][0]
            >= max(d["schedule"][k][1] for k in ("volume", "granular")),
            "dependency",
        )
    if local["raw"]:
        key = "/".join(
            ["SIM", s.order, s.order + "-read", "D01", d["run"], s.item, "1"]
        )
        test(
            local["raw"] == device["raw"]
            and local["token"] == key
            and local["sha"] == sha256(local["raw"].encode()).hexdigest(),
            "spool",
        )
    test(
        bool(local["raw"]) == ("queued" in names)
        and ("returned" in names) == bool(local["returned"]),
        "durability",
    )
    if "returned" in names:
        permitted = [
            e for e in log if e["event"] == "permission" and e["granted"] and e["clear"]
        ]
        sequence = ["start", "accepted", "done", "queued", "returned"]
        test(
            [name for name in names if name in sequence] == sequence
            and len(permitted) == 1
            and permitted[0]["run"] == device.get("run")
            and permitted[0]["clock"] >= device["release"]
            and names.index("queued")
            < permitted[0]["seq"]
            < next((e["seq"] for e in log if e["phase"] == "return"), -1)
            < names.index("returned"),
            "permission",
        )
        test(
            local["returned"] == s.item == d["inventory"][d["home"]]
            and d["custody"] == d["home"],
            "home",
        )
    if expected:
        test(
            d["braked"]
            and d["inhibited"]
            and not local["closed"]
            and not local["receipt"]
            and names[-1] == "held"
            and "LOG04" not in codes
            and d["locks"]["lane"] == s.order,
            "hold",
        )
        if fault == "jam":
            test(
                verify(run.benches["recovery"], {})
                and set(d["quarantine"]) == {s.item, s.lot}
                and d["queue"] == ["review"]
                and d["brake"]
                and d["locks"]["bench"] == s.order,
                "isolation",
            )
        else:
            test(
                codes[-1] == expected
                and not checks[-1]["ok"]
                and all(e["ok"] for e in checks[:-1]),
                "first_stop",
            )
        if fault == "conflict":
            test(
                received
                and received["raw"] != local["raw"]
                and d["outbox"]["raw"] == local["raw"]
                and local["returned"] == s.item,
                "conflict_preserved",
            )
        else:
            test(
                not received
                and not local["returned"]
                and "return" not in {e["phase"] for e in log},
                "no_return",
            )
            if expected.startswith("DEV"):
                test(
                    d["slots"]["reader"] == s.item
                    and not d["access"]
                    and bool(device)
                    and bool(local["raw"]) == (fault == "timeout"),
                    "retained",
                )
            else:
                test(
                    not device
                    and not local["raw"]
                    and (
                        d["inventory"][d["home"]] == s.item
                        if fault == "wrong_site"
                        else d["slots"]["nest"] == s.item
                    ),
                    "no_start",
                )
    zones = []
    if not run.stop:
        test(set(unique) == NORMAL and all(e["ok"] for e in checks), "coverage")
        for name in ("tooling", "volume", "granular", "room"):
            test(
                verify(
                    run.benches[name],
                    dict(**run.settings, release=6 if fault == "late" else 3),
                ),
                name,
            )
        test(
            bool(received)
            and received["raw"] == local["raw"]
            and local["receipt"] == d["posted"][s.order][-1]
            and names[-1] == "closed",
            "receipt",
        )
        test(
            [code for code in codes if code.startswith("LOG")]
            == ["LOG02", "LOG01", "LOG03", "LOG04"],
            "closure_order",
        )
        zones = paired(run, raw)
        ref = raw["reference"]
        test(
            len(zones) == 8
            and all(
                abs(
                    z["corrected"] * (ref["white"] - ref["black"])
                    + ref["black"]
                    - z["raw"]
                )
                < 1e-12
                for z in zones
            ),
            "correction",
        )
    retries = {
        "start_lost": ["start", "query_start", "accepted"],
        "offline": ["queued", "offline", "returned", "reopen", "posted", "closed"],
        "receipt_lost": ["returned", "lost", "lookup", "closed"],
    }
    if fault in retries:
        sequence = retries[fault]
        test([name for name in names if name in sequence] == sequence, "reconciliation")
    if fault in {"late", "timeout"}:
        test(d.get("queries") == [1, 3, 4, 6], "deadline")
    return dict(
        ok=not failures,
        issues=failures,
        expected=expected,
        codes=unique,
        local=local,
        captured=device.get("raw"),
        received=received.get("raw"),
        zones=zones,
    )


def record(run, audit):
    s = run.mobile
    d = s.state
    v = run.benches.get("volume")
    local = audit["local"]
    zones = audit["zones"]

    def error(key):
        return mean(abs(z["truth"] - z[key]) for z in zones) if zones else None

    return dict(
        **run.settings,
        order=s.order,
        item=s.item,
        home=d["home"],
        run=d.get("run", ""),
        ok=audit["ok"],
        issues=" ".join(audit["issues"]),
        expected=audit["expected"],
        stop=run.stop,
        reason=run.reason,
        abilities=len(audit["codes"]),
        events=len(run.timeline),
        starts=d.get("commands", 0),
        returned=bool(local["returned"]),
        posted=bool(local["receipt"]),
        closed=bool(local["closed"]),
        error_ul=v.state.get("error_ul") if v else None,
        raw_mae=error("raw"),
        corrected_mae=error("corrected"),
        sha=local["sha"],
        trace_sha=fingerprint(
            [run.timeline, {k: b.trace for k, b in run.benches.items()}]
        ),
    )
