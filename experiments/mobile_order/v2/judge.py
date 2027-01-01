"""End-of-mission audit using pixels, observed motion and independent ownership checks."""

from hashlib import sha256
from .scene import decode

STOPS = {
    "displaced": ("localization", 4),
    "timeout": ("timeout", 4),
    "identity": ("identity", 0),
    "occluded": ("unreadable", 0),
    "missing_tip": ("out_of_stock", 2),
    "full": ("waste_full", 2),
}


def assess(p, row):
    problems = []

    def verify(ok, why):
        if not ok:
            problems.append(why)

    scene = row["mode"]
    expected, n = STOPS.get(scene, ("", 6))
    verify(
        row["reason"] == expected and row["closed"] == bool(not expected), "terminal"
    )
    path = ["nest", "W202", "nest", "D303", "nest", "S101"]
    verify(
        [m["to"] for m in row["moves"]] == path[:n]
        and all(m["mm"] < 4 for m in row["moves"]),
        "path",
    )
    holder = path[n - 1] if n else "S101"
    verify(
        row["holder"] == holder
        and p.touches("sample", "pad" + holder)
        and p.d.body("sample").xmat[-1] > 0.998
        and not p.gripped,
        "support",
    )
    trace = row["trace"]

    def events(name):
        return [e for e in trace if e["event"] == name]

    def replies(name):
        return [e["value"] for e in events("reply") if e["code"] == name]

    moves = [e["code"] for e in events("command") if e["code"].startswith("PICK")]
    verify(moves == [f"PICK0{i}" for i in range(1, 7)] * n, "sequence")
    verify(
        len([e for e in events("grip") if e["object"] == "sample"]) == n
        and (not n or (row["min_N"] or 0) > 0.01),
        "contact",
    )
    verify(len(p.images) == len(row["images"]) > 0, "image_count")
    for rgb, record in zip(p.images, row["images"]):
        verify(sha256(rgb.tobytes()).hexdigest() == record["sha"], "pixel_digest")
        if record["kind"] != "empty":
            verify(decode(rgb[40:200, 80:240]) == record["read"], "decoder")
    readings = [
        i["read"][0] if i["read"] else None
        for i in row["images"]
        if i["kind"] == "sample"
    ]
    verify(readings == replies("ID02") and len(readings) >= n, "pixel_source")
    if scene == "occluded":
        verify(readings == [None] * 6, "not_occluded")
    elif scene == "identity":
        verify(readings == ["B00000000"] and readings[0] != row["item"], "wrong_code")
    else:
        verify(set(readings) == {row["item"]}, "read_error")
    uses = (
        0
        if scene in ("full", "identity", "occluded")
        else 1
        if scene == "missing_tip"
        else 2
    )
    sequence = [
        e["event"] for e in trace if e["event"] in ("mount", "volume", "eject", "park")
    ]
    verify(sequence == ["mount", "volume", "eject", "park"] * uses, "tools")
    verify(
        len(row["volumes"]) == uses
        and all(
            v["ok"]
            and v["scale_off"]
            and v["well"] == row["item"]
            and abs(v["error_ul"]) <= 2
            for v in row["volumes"]
        ),
        "volume",
    )
    verify(
        not any(p.d.eq_active) and len(row["bin"]) == (2 if scene == "full" else uses),
        "bin",
    )
    for i in range(uses):
        verify(
            row["holes"][i] == "spent"
            and p.touches(f"tip{i}", f"waste{i}")
            and p.touches(f"nose{i}", f"rack{i}"),
            "tip_contact",
        )
    keys = [row["item"] + "/" + s for s in ("inspect", "read")]
    verify(row["starts"] == (keys if n >= 4 else []), "starts")
    verify(row["posted"] == (keys if not expected else []), "posted")
    if not expected:
        verify(
            list(row["saved"]) == keys
            and row["posted"] == keys
            and len(set(row["saved"].values())) == 2,
            "closure",
        )
    if scene == "wait":
        verify(replies("DEV02").count(None) == 4, "wait")
    if scene == "timeout":
        verify(replies("DEV03")[-6:] == [False] * 6, "timeout")
    if scene in ("restart", "displaced"):
        verify(
            len(events("restart")) == 1
            and len(events("reconcile")) == int(scene == "restart"),
            "recovery",
        )
        if scene == "restart":
            restart = next(i for i, e in enumerate(trace) if e["event"] == "restart")
            after = [e["code"] for e in trace[restart:] if e["event"] == "command"]
            verify(after[:3] == ["ID01", "ID02", "DEV02"], "rescan")
        else:
            verify(replies("ID01")[-1] is None, "pose")
    if scene == "shift":
        verify(any(r["dx"] >= 5 for r in replies("NAV01")), "shift")
    return problems
