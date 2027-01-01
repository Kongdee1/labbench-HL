"""Run a stateful simulation, with optional persistent receipts. No hardware drivers."""

import argparse
import json
from pathlib import Path
import sys

from .jobs import LABELS, DOMAINS, ACTIONS, catalog, execute
from .journal import persist
from .run import frozen
from .station import channel


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "job", nargs="?", default="all", help="all, list, job name or capability ID"
    )
    p.add_argument("--seed", type=int, default=42000)
    condition = p.add_mutually_exclusive_group()
    condition.add_argument("--fault", choices=sorted(ACTIONS), metavar="ID")
    condition.add_argument("--missing", choices=sorted(ACTIONS), metavar="ID")
    p.add_argument(
        "--target",
        type=int,
        choices=(150, 200, 350, 420),
        help="synthetic volume target in µL",
    )
    p.add_argument(
        "--multiplier", type=int, choices=(1, 2), help="virtual retention condition"
    )
    p.add_argument(
        "--release",
        type=int,
        help="first device clock tick at which access is permitted",
    )
    p.add_argument("--database", type=Path, help="local SQLite receipt file")
    p.add_argument("--request", help="idempotency key for the requested batch")
    p.add_argument(
        "--json",
        action="store_true",
        help="include all observations and station states",
    )
    a = p.parse_args()
    if a.job == "list":
        for key, title in catalog().items():
            print(key, ACTIONS[key], title)
        return 0
    if bool(a.database) != bool(a.request):
        p.error("--database and --request must be specified together")
    code = a.job.upper() if a.job.upper() in ACTIONS else None
    selected = ACTIONS[code] if code else a.job
    inject = a.fault or a.missing
    if selected == "all" and inject:
        selected = ACTIONS[inject]
    if selected not in (*LABELS, "all"):
        p.error("unknown job or action")
    if inject and ACTIONS[inject] != selected:
        p.error("injected action not in requested job")
    if a.release is not None and (
        selected not in ("all", "room") or not 1 <= a.release <= 100
    ):
        p.error("invalid release setting")
    if (a.target or a.multiplier) and selected not in ("all", "volume"):
        p.error("volume settings require the volume job")
    version = frozen()
    rows = []
    with channel(version) as step:
        for job in LABELS if selected == "all" else [selected]:
            request = dict(
                job=job, seed=a.seed, fault=a.fault or "", missing=a.missing or ""
            )
            if job == "volume":
                request.update(target=a.target or 200, multiplier=a.multiplier or 1)
            elif job == "room":
                request.update(release=a.release or 3)
            try:
                if a.database:
                    key = a.request + "/" + job
                    row = persist(a.database, key, version, request)
                else:
                    row = execute(step, **request)
            except (ValueError, OSError) as exc:
                p.error(str(exc))
            rows.append(row)
            if a.json:
                continue
            count = len({e["id"] for e in row["trace"]})
            print(
                LABELS[job],
                row["outcome"],
                f"{count}/{len(DOMAINS[job])}",
                len(row["trace"]),
                "条记录",
                row["stop"],
                row["reason"],
                "已存结果" if row.get("cached") else "",
            )
            for event in row["trace"]:
                if event["id"] == code:
                    print(json.dumps(event, ensure_ascii=False, indent=2))
    if a.json:
        print(
            json.dumps(
                dict(policy=version, orders=rows),
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )
        )
    return (
        2
        if any(r["outcome"] == "invalid" for r in rows)
        else int(any(r["outcome"] == "held" for r in rows))
    )


if __name__ == "__main__":
    sys.exit(main())
