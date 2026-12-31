"""Inspect an action in context or run all five dry demonstration jobs."""

import argparse
import json

from ..v2.jobs import ACTIONS, DOMAINS, LABELS, catalog, execute
from .challenges import CHECKS, alter
from .channel import channel, AUDIT, checked_receipt
from .run import frozen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "name", nargs="?", default="all", help="list, all, job or action ID"
    )
    parser.add_argument("--seed", type=int, default=52000)
    parser.add_argument(
        "--baseline", action="store_true", help="run the frozen C2 comparison"
    )
    parser.add_argument("--target", type=int, choices=(150, 200, 350, 420))
    parser.add_argument("--multiplier", type=int, choices=(1, 2))
    parser.add_argument("--release", type=int, choices=range(1, 101), metavar="1-100")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fault", choices=ACTIONS, metavar="ID")
    mode.add_argument("--missing", choices=ACTIONS, metavar="ID")
    mode.add_argument(
        "--probe",
        action="store_true",
        help="replay the new contradiction for each occurrence of an ID",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    key = args.name.upper() if args.name.upper() in ACTIONS else None
    if args.name == "list":
        for k, title in catalog().items():
            print(k, ACTIONS[k], title, CHECKS[k][0])
        return 0
    if args.probe and (not key or args.baseline):
        parser.error(
            "use --probe with one action ID; it already includes both versions"
        )
    inject = args.fault or args.missing
    selected = ACTIONS[key] if key else args.name
    if selected == "all" and inject:
        selected = ACTIONS[inject]
    if selected not in (*LABELS, "all") or inject and ACTIONS[inject] != selected:
        parser.error("unknown job or injection outside job")
    if (args.multiplier or args.target) and selected not in ("all", "volume"):
        parser.error("volume settings require a volume job")
    if args.release and selected not in ("all", "room"):
        parser.error("release requires room")
    rows = []
    tuning = frozen()
    with channel(None if args.baseline or args.probe else tuning) as step:
        for job in LABELS if selected == "all" else [selected]:
            opts = {}
            if job == "room":
                opts.update(release=args.release or 3)
            if job == "volume":
                opts.update(target=args.target or 200, multiplier=args.multiplier or 1)
            rows.append(
                execute(
                    step,
                    job,
                    args.seed,
                    fault=args.fault or "",
                    missing=args.missing or "",
                    **opts,
                )
            )
        if args.probe:
            samples = []
            with channel(tuning) as candidate:
                for e in rows[0]["trace"]:
                    if e["id"] != key:
                        continue
                    original = e["inputs"]
                    changed = alter(key, original)
                    factor = e["plant"]["factor"] if key == "VOL06" else 1
                    result = (
                        checked_receipt(key, changed)
                        if key in AUDIT
                        else candidate(key, changed, factor)
                    )
                    samples.append(
                        dict(
                            index=e["index"],
                            original=original,
                            changed=changed,
                            C2=step(key, changed, factor),
                            C3=result,
                        )
                    )
            if not samples:
                parser.error("action not reached")
            print(
                json.dumps(
                    dict(id=key, challenge=CHECKS[key][0], examples=samples),
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return int(any("stop" not in r["C3"] for r in samples))
    if args.json:
        print(
            json.dumps(
                dict(version="C2" if args.baseline else "C3", jobs=rows),
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for row in rows:
            job = row["job"]
            count = len({e["id"] for e in row["trace"]})
            print(
                LABELS[job],
                row["outcome"],
                f"{count}/{len(DOMAINS[job])}",
                row["stop"],
                row["reason"],
            )
            for event in row["trace"]:
                if event["id"] == key:
                    print(json.dumps(event, ensure_ascii=False, indent=2))
    return max({"complete": 0, "held": 1, "invalid": 2}[r["outcome"]] for r in rows)


if __name__ == "__main__":
    raise SystemExit(main())
