"""Reconstruct the four-tube job from the independent clock, inventory movements and gel."""

from collections import Counter
from hashlib import sha256
from .ledger import STOCK, KIT, digest
from .optics import read, profiles

STOPS = dict(
    normal="closed",
    restart="closed",
    cold="cold_unverified",
    wrong_stock="vial_identity",
    missing_tip="tip_absent",
    wrong_tube="tube_identity",
    lid="seal",
    no_permit="no_release",
    swap_lane="lane_identity",
    weak_control="gel_control",
    wrong_ack="receipt",
)


def audit(r, pixels):
    issues = list(r["issues"])

    def check(ok, name):
        if not ok:
            issues.append(name)

    e = r["events"]

    def where(label):
        return [x for x in e if x["event"] == label]

    names = [x["event"] for x in e]

    def sequence(*labels):
        indices = [names.index(k) if k in names else -1 for k in labels]
        return min(indices) >= 0 and all(i < j for i, j in zip(indices, indices[1:]))

    scene = r["scene"]
    closed = r["status"] == "closed"
    check(r["status"] == STOPS[scene], "outcome")
    check(
        closed == bool(r["receipt"]) == bool(where("closed"))
        and names[-1] == ("closed" if closed else "hold"),
        "false_close",
    )
    check(
        [t["t"] for t in e] == sorted(t["t"] for t in e) and e[-1]["t"] == r["steps"],
        "time",
    )
    check(r["min_mm"] >= 50 and r["max_mm"] < 4 and r["offset_mm"] < 4, "motion")
    check(all(t["code"] == f'B{t["load"]+1:08x}' for t in where("scan")), "scan")
    handoff = [(m["cart"], m["load"], m["src"], m["to"]) for m in r["moves"]]
    routes = [
        [
            (0, "pad0", "nest0"),
            (0, "nest0", "pad1"),
            (0, "pad1", "nest0"),
            (0, "nest0", "pad0"),
        ],
        [
            (1, "pad1", "nest1"),
            (1, "nest1", "pad2"),
            (2, "pad2", "nest2"),
            (2, "nest2", "pad3"),
            (2, "pad3", "nest2"),
        ],
        [(2, "pad3", "side2")],
    ]
    for k, expected in enumerate(routes):
        actual = [(i, s, t) for i, load, s, t in handoff if load == k]
        check(actual == (expected if closed else expected[: len(actual)]), "route")
    for event in where("reach"):
        if event["src"] == "pad2":
            check(
                len(where("permit")) == 1 and where("permit")[0]["t"] < event["t"],
                "early_release",
            )
    book = r["tally"]
    entries = book["entries"]
    # Rebuild per-container balances from the event log, including partial runs.
    remaining = Counter({"stock-" + k: v["box_ul"] for k, v in STOCK.items()})
    tips = book["tips"]
    check(
        len(set(tips)) == len(tips) == len(entries) == len(where("eject")), "tip_count"
    )
    for label in ("tip_pick", "aspirate", "dispense", "eject"):
        check(
            [(x["src"], x["dst"], x["tip"], x["ul"]) for x in where(label)]
            == [(x["src"], x["dst"], x["tip"], x["ul"]) for x in entries],
            "provenance_" + label,
        )
    check(
        [n for n in names if n in ("tip_pick", "aspirate", "dispense", "eject")]
        == ["tip_pick", "aspirate", "dispense", "eject"] * len(entries),
        "tip_order",
    )
    tubes = where("tube")
    check(len(tubes) == len({x["vessel"] for x in tubes}), "duplicate_tube")
    role = {t["vessel"]: t["role"] for t in tubes}
    recipe = Counter()
    for x in entries:
        s, d, v, tag = x["src"], x["dst"], x["ul"], x["tag"]
        remaining[s] -= v
        remaining[d] += v
        check(v > 0 and remaining[s] >= 0, "balance")
        if s.startswith("stock-"):
            check(
                role.get(d) == tag == s[6:] and v == STOCK[tag]["portion_ul"], "stock"
            )
        elif d.startswith("P"):
            check(role.get(s) == tag and tag in ("MM", "PM", role.get(d)), "mix")
            recipe[d, tag] += v
        elif d.startswith("G"):
            check(role.get(s) == tag == KIT["lanes"][int(d[1]) - 1] and v == 10, "lane")
        else:
            check(False, "destination")
    actual = {s: sum(cell.values()) for s, cell in book["remaining"].items()}
    check(
        Counter(actual) == remaining
        and sum(actual.values()) == sum(v["box_ul"] for v in STOCK.values()),
        "balance",
    )
    starts = where("start")
    check(len(starts) <= 1 and len(starts) == int(bool(r["run"])), "duplicate_start")
    if starts:
        check([x["cycle"] for x in where("cycle")] == list(range(1, 31)), "cycle")
        check(
            sequence(
                "setup", "seal", "mix", "sealed_rack", "lock", "start", "complete"
            ),
            "order",
        )
        check(
            len(where("seal")) == 4 and all(x["locked"] for x in where("seal")), "cap"
        )
        check(
            all(
                x["run"] == r["run"]
                for x in starts + where("recover") + where("permit") + where("complete")
            ),
            "run_binding",
        )
        check(
            recipe
            == Counter(
                {
                    (f"P{i}", key): v
                    for i, k in enumerate("ABHD", 1)
                    for key, v in [("MM", 15), ("PM", 10), (k, 5)]
                }
            ),
            "components",
        )
    if scene == "restart":
        check(
            sequence("start", "disconnected", "recover", "complete", "permit"),
            "restart",
        )
    if scene == "no_permit":
        check(
            r["seats"][1] == "pad2" and r["device"] == "locked" and not where("permit"),
            "hold",
        )
    if scene in ("cold", "wrong_stock", "missing_tip", "wrong_tube", "lid"):
        check(not starts, "pre_start")
    if scene == "swap_lane":
        check(len(where("lane_scan")) == 2 and pixels is None, "reject_swap")
    if pixels is not None:
        check(
            sha256(pixels.tobytes()).hexdigest()
            == r["image_sha"]
            == where("image")[0]["raw"],
            "image",
        )
        try:
            result = read(profiles(pixels))
        except ValueError as problem:
            check(
                str(problem) == "control"
                and scene == "weak_control"
                and r["gel"] is None,
                "invalid_gel",
            )
        else:
            check(
                result == r["gel"] and result["calls"] == {"A": "H", "B": "D"},
                "optical",
            )
    if scene == "wrong_ack":
        check(where("ack") and not r["receipt"], "receipt")
    if closed:
        check(
            sequence(
                "permit",
                "gel_pack",
                "gel_run",
                "image",
                "classify",
                "post_store",
                "ack",
                "closed",
            ),
            "archive",
        )
        check(
            all(remaining[f"P{i}"] == 20 for i in range(1, 5))
            and all(remaining[f"G{i}"] == 10 for i in range(1, 6)),
            "residual",
        )
        check(
            r["seats"] == ["pad0", "nest2", "side2"]
            and len(where("scan")) == 6
            and len(tubes) == 11,
            "custody",
        )
        check(
            len(entries) == 24
            and not any(book["supplies"].values())
            and set(role) <= set(book["sealed"]),
            "consumables",
        )
        token = digest(
            [r["order"], r["run"], r["image_sha"], r["gel"], KIT["lanes"], entries]
        )
        check(
            pixels is not None
            and token
            == r["receipt"]
            == where("ack")[0]["receipt"]
            == where("closed")[0]["receipt"],
            "receipt",
        )
    return issues
