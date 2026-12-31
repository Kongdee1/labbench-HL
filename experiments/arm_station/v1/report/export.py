"""Regenerate the public station report from recorded evidence. No simulation."""

import csv
import json
from math import ceil
from pathlib import Path
from statistics import mean, median

from ..study import HERE, read, orders, status
from ..integrated import study as suite


def cups(row, batch):
    t = row["log"][1]["t"]
    for i in range(3):
        e = {p["action"]: p for p in row["log"] if p["i"] == i}
        a, b = e["place"]["leg"], e["move"]["leg"]
        r = e["receive"]
        want = 1000 if row["group"] == "water" and i == 1 else 500
        case = e["dispense"]["case"]
        last = case["events"][-1]
        yield dict(
            batch=batch,
            group=row["group"],
            seed=row["seed"],
            cup=r["cup"],
            index=i + 1,
            target_mg=want,
            net_mg=r["net_mg"],
            error_mg=round(r["net_mg"] - want, 6),
            channel1_mg=r["values"][0],
            channel2_mg=r["values"][1],
            lost_mg=r["lost_mg"],
            waste_mg=last["mg"][3],
            source_left_mg=e["dispense"]["source_left"],
            tips=last["phase"][2] - case["startTips"],
            topups=case["doses"] - 1,
            cup_s=round(e["archive"]["t"] - t, 5),
            dose_s=round(last["t"], 5),
            place_mm=a["error_mm"],
            arrival_mm=b["error_mm"],
            tilt_deg=b["tilt_deg"],
            rise_mm=b["rise_mm"],
            clearance_mm=b["clearance_mm"],
            force_N=max(a["peak_N"], b["peak_N"]),
            stable_s=min(a["stable_s"], b["stable_s"]),
        )
        t = e["archive"]["t"]


def metrics(rows, batch):
    data = [x for r in rows if r["closed"] for x in cups(r, batch)]
    times = [r["seconds"] for r in rows if r["closed"]]
    errors = [abs(x["error_mg"]) for x in data]

    def col(k):
        return [x[k] for x in data]

    def p95(x):
        return sorted(x)[ceil(0.95 * len(x)) - 1]

    return dict(
        n=len(rows),
        closed=len(times),
        cups=len(data),
        median_s=median(times),
        p95_s=p95(times),
        mean_s=mean(times),
        min_s=min(times),
        max_s=max(times),
        bias_mg=mean(col("error_mg")),
        mae_mg=mean(errors),
        p95_mg=p95(errors),
        max_mg=max(errors),
        waste_mg=mean(col("waste_mg")),
        peak_N=max(col("force_N")),
        max_tilt=max(col("tilt_deg")),
        peak_rise_mm=max(col("rise_mm")),
        min_clearance_mm=min(col("clearance_mm")),
        loss_mg=sum(col("lost_mg")),
        max_place_mm=max(col("place_mm")),
        max_arrival_mm=max(col("arrival_mm")),
        stable_s=min(col("stable_s")),
        min_cup_s=min(col("cup_s")),
        max_cup_s=max(col("cup_s")),
        cup60=sum(x <= 60 for x in col("cup_s")),
        dose60=sum(x <= 60 for x in col("dose_s")),
        topups2=sum(x <= 2 for x in col("topups")),
        max_topups=max(col("topups")),
        tips=sum(col("tips")),
    )


def csvfile(dest, rows):
    with dest.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(folder=HERE):
    folder.mkdir(exist_ok=True, parents=True)
    panel = []
    records = []
    items = []
    stats = {}
    for batch, path in (
        ("integrated", "integrated/validation"),
        ("liquid", "validation"),
    ):
        rows = read(HERE / path)
        normal = []
        for n, row in enumerate(rows, 1):
            combined = batch == "integrated"
            r = row["stages"].get("liquid", {}) if combined else row
            mode = (
                "door_block"
                if combined and row["job"][2] == "door_block"
                else row["job"][4]
                if combined
                else r["mode"]
            )
            verified = suite.audit(row) if combined else status(r)
            assert verified == row["verified" if combined else "ok"]
            if mode == "normal":
                normal.append(r)
                if r["closed"]:
                    items.extend(cups(r, batch))
            job = row.get("job", [""] * 8)
            record = dict(
                batch=batch,
                number=n,
                part=job[0],
                wire=job[1],
                layout=job[2],
                p0_seed=job[5],
                p1_seed=job[6],
                group=r.get("group", ""),
                seed=r.get("seed", ""),
                mode=mode,
                liquid_s=r.get("seconds", ""),
                closed=row.get("closed", ""),
                stop=r.get("stop", "") or row.get("stop", ""),
                archived=len(r.get("history", [])),
                verified=verified,
            )
            records.append(record)
            events = []
            for e in r.get("log", []):
                events.append(
                    [
                        e["i"],
                        e["action"],
                        e["t"],
                        e["ok"],
                        e.get("net_mg"),
                        e.get("leg", {}).get("tilt_deg"),
                        len(e.get("clean", {}).get("samples", [])),
                    ]
                )
            panel.append(dict(record, events=events))
        stats[batch] = {
            "all": metrics(normal, batch),
            **{
                g: metrics([r for r in normal if r["group"] == g], batch)
                for g in orders.GROUPS
            },
        }
    csvfile(folder / "orders.csv", records)
    csvfile(folder / "cups.csv", items)
    (folder / "metrics.json").write_text(
        json.dumps(stats, indent=2, allow_nan=False) + "\n"
    )
    layout = Path(__file__).with_name("layout.html")
    levels = json.loads((HERE / "trace/validation/levels.json").read_text())
    obj = dict(orders=panel, metrics=stats, levels=levels["levels"])
    (folder / "index.html").write_text(
        layout.read_text().replace(
            "/*DATA*/", json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        )
    )


if __name__ == "__main__":
    main()
