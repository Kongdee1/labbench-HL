"""Write a compact matched-order table to stdout, retaining unfinished attempts."""

import csv
import json
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parents[1] / "flow/marked/validation/rows.json"


def export(stream):
    rows = json.loads(SOURCE.read_text())
    writer = csv.writer(stream, lineterminator="\n")
    fields = [
        "completed",
        "stop",
        "attempts",
        "pin_s",
        "pin_peak_N",
        "hold_error_mm",
        "out_mm",
        "back_mm",
    ]
    writer.writerow(
        ["group", "model", "mode", "seed"]
        + [v + "_" + k for v in ("marked", "blind") for k in fields]
    )
    pairs = {}
    for r in rows:
        if not (
            r["group"] == "P0"
            or (r["group"] == "P1" and r["mode"] in ("fixed", "shift", "swap"))
        ):
            continue
        case = tuple(r[k] for k in ("group", "name", "mode", "seed"))
        result = r["result"]
        stages = result.get("stages") or {
            e["event"]: e["outcome"] for e in result["log"] if "outcome" in e
        }
        pin = stages.get("pin") or stages["dock"]
        out = stages["issue"]["events"][-1]["error_mm"]
        back = stages["return"]["events"][-1]["error_mm"] if r["ok"] else None
        pair = pairs.setdefault(case, {})
        if r["variant"] in pair:
            raise ValueError("duplicate order")
        pair[r["variant"]] = [
            int(r["ok"]),
            result["stop"],
            pin["attempts"],
            pin["seconds"],
            pin["peak_z_n"],
            pin["error_at_hold"],
            out,
            back,
        ]
    if len(pairs) != 27:
        raise ValueError("incomplete paired sample")
    for case, pair in pairs.items():
        writer.writerow([*case, *pair["marked"], *pair["blind"]])


if __name__ == "__main__":
    export(sys.stdout)
