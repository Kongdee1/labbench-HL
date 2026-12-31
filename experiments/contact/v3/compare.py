"""Audit recorded draws and compare step sensitivity without changing task scores."""

from dataclasses import asdict
import csv
import json
import sys
from .model import PARTS, HERE, variation
from .run import pin, summary


def archive(folder):
    base = HERE / folder
    meta = json.loads((base / "manifest.json").read_text())
    rows = [json.loads(s) for s in (base / "rows.jsonl").read_text().splitlines()]
    if pin() != meta["inputs"] or len(rows) != len(meta["cases"]):
        raise ValueError("frozen input mismatch")
    for r, c in zip(rows, meta["cases"], strict=True):
        if [r["name"], r["seed"], r["step_ms"] / 1000] != c or meta["draws"][
            str(r["seed"])
        ] != asdict(variation(r["seed"])):
            raise ValueError("case mismatch")
    if folder == "sensitivity" and summary(rows) != json.loads(
        (base / "summary.json").read_text()
    ):
        raise ValueError("reported result mismatch")
    return rows


def compare():
    rows = archive("sensitivity") + archive("quarter")
    for name in PARTS:
        previous = None
        for dt in (1.0, 0.5, 0.25):
            selected = {
                r["seed"]: r for r in rows if r["name"] == name and r["step_ms"] == dt
            }
            if (
                len(selected) != 13
                or 0 not in selected
                or (previous and selected.keys() != previous.keys())
            ):
                raise ValueError("missing pair")

            def delta(field):
                if not previous:
                    return None
                return round(
                    max(
                        abs(r[field] - previous[k][field]) for k, r in selected.items()
                    ),
                    5,
                )

            def largest(field):
                return max(r[field] for r in selected.values())

            yield dict(
                name=name,
                dt_ms=dt,
                nominal_ok=selected[0]["seated"],
                perturbed_pick=sum(r["picked"] for k, r in selected.items() if k),
                perturbed_seat=sum(r["seated"] for k, r in selected.items() if k),
                flips=sum(
                    any(previous[k][f] != r[f] for f in ("picked", "seated"))
                    for k, r in selected.items()
                )
                if previous
                else None,
                max_overlap_mm=largest("max_pad_overlap_mm"),
                max_single_contact_n=largest("peak_single_contact_n"),
                max_wrist_n=largest("peak_z_n"),
                max_z_speed_mm_s=largest("max_z_mm_s"),
                max_end_error_mm=largest("error_mm"),
                delta_end_error_mm=delta("error_mm"),
                delta_peak_wrist_n=delta("peak_z_n"),
                delta_contact_n=delta("peak_single_contact_n"),
            )
            previous = selected


if __name__ == "__main__":
    rows = list(compare())
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
