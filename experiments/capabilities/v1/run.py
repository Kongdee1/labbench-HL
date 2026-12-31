"""CLI for the isolated C1 development, freeze, fresh public check and read-only replay."""

import argparse
import csv
import io
import json
import platform
import secrets
import subprocess
from . import flows
from .cases import samples
from .study import (
    HERE,
    ROOT,
    WARMUP,
    CANDIDATES,
    MODES,
    channel,
    encode,
    files,
    matrix,
    sha,
    read,
    write,
    run_set,
    score,
)

FREEZE = HERE / "freeze.json"
DEV = HERE / "development/report.json"
START = HERE / "validation/start.json"
PARAMS = HERE / "parameters.csv"


def git(*args):
    return subprocess.check_output(["git", *args], text=True, cwd=ROOT).strip()


def snapshot():
    dev = read(DEV)
    digests = files()
    return dict(
        python=platform.python_version(),
        dependencies="stdlib",
        development=sha(DEV.read_bytes()),
        files=digests,
        policies={
            name: sha(
                encode(
                    [p, {k: v for k, v in digests.items() if k.startswith("policies/")}]
                )
            )
            for name, p in CANDIDATES.items()
        },
        selected=dev["selected"],
        params=CANDIDATES[dev["selected"]],
    )


def checked():
    frozen = read(FREEZE)
    if frozen["snapshot"] != snapshot():
        raise ValueError("frozen inputs differ")
    return frozen["snapshot"]["selected"]


def fresh(path):
    if path.exists():
        raise FileExistsError(f"preserve original {path}")


def export(selected):
    out = io.StringIO()
    data = matrix("c0", selected)
    writer = csv.DictWriter(out, fieldnames=list(data[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return out.getvalue()


def verify():
    selected = checked()
    work = read(START)
    assert work["start"] >= 1000000 and work["freeze_sha256"] == sha(
        FREEZE.read_bytes()
    )
    run_set("development", WARMUP, 12, CANDIDATES, False)
    run_set("validation", work["start"], 64, dict.fromkeys(["c0", selected]), False)
    for name in dict.fromkeys(["c0", selected]):
        flows.replay(work["start"], name, False)
    assert PARAMS.read_text() == export(selected)
    print("Replayed development, validation, linked jobs and all parameter rows.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "command",
        choices=["development", "freeze", "validate", "audit", "show", "flow"],
    )
    p.add_argument("key", nargs="?", help="action ID or job family")
    p.add_argument("--mode", default="normal")
    p.add_argument("--seed", type=int, default=WARMUP)
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("requires active integrity assertions")
    if args.command == "development":
        fresh(DEV)
        fresh(FREEZE)
        run_set("development", WARMUP, 12, CANDIDATES, True)
    elif args.command == "freeze":
        fresh(FREEZE)
        if git("status", "--porcelain", "--", *files()):
            raise ValueError("commit the study first")
        write(FREEZE, dict(source=git("rev-parse", "HEAD"), snapshot=snapshot()))
    elif args.command == "validate":
        chosen = checked()
        fresh(START)
        if git("status", "--porcelain", "--", str(FREEZE)):
            raise ValueError("commit the freeze first")
        START.parent.mkdir(exist_ok=True)
        start = 1000000 + secrets.randbelow(999000000)
        write(
            START,
            dict(
                start=start,
                commit=git("rev-parse", "HEAD"),
                freeze_sha256=sha(FREEZE.read_bytes()),
            ),
        )
        names = dict.fromkeys(["c0", chosen])
        run_set("validation", start, 64, names, True)
        for name in names:
            flows.replay(start, name, True)
        PARAMS.write_text(export(chosen))
    elif args.command == "audit":
        verify()
    else:
        with channel(CANDIDATES[checked()]) as step:
            if args.command == "show":
                case = samples(args.seed).get(args.key)
                if case is None or args.mode not in MODES:
                    p.error("unknown action or condition")
                obs = case.input(args.mode)
                row = dict(inputs=obs, **score(case, args.mode, step(case.code, obs)))
            else:
                if (
                    args.key not in flows.JOBS
                    or args.mode not in flows.JOBS[args.key][1]
                ):
                    p.error("unknown job or condition")
                row = flows.execute(step, args.seed, args.key, args.mode)
            print(json.dumps(row, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
