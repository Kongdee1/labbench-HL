"""Run and audit public MO1 pairs with a fresh process per policy batch."""

import argparse
import collections
import gzip
import hashlib
import json
import math
import pathlib
import platform
import select
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager

from .station import Room, NORMAL, STOPS, STRESS, Rejected

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
POLICIES = ROOT / "policies/mobile_order"
LOCK = HERE / "freeze.json"
FILES = ("run.py", "station.py", "worker.py", "API.md", "PROTOCOL.md")
PREFIX = 2027010100
GROUPS = NORMAL + STOPS


def encoded(obj):
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def code(name):
    return (POLICIES / (name + ".py")).read_bytes()


def manifest(names):
    return {
        str(file.relative_to(ROOT)): {
            "sha256": sha(file.read_bytes()),
            "bytes": file.stat().st_size,
        }
        for file in [HERE / f for f in FILES] + [POLICIES / (n + ".py") for n in names]
    }


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


@contextmanager
def worker(name):
    # Two one-way pipes. No job is passed on the command line.
    with tempfile.TemporaryDirectory() as tmp:
        p = subprocess.Popen(
            [sys.executable, "-I", "-S", "-B", str(HERE / "worker.py")],
            cwd=tmp,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            env={},
        )
        p.stdin.write(encoded(code(name).decode()) + b"\n")

        def query(**msg):
            p.stdin.write(encoded(msg) + b"\n")
            p.stdin.flush()
            if not select.select([p.stdout], [], [], 2)[0]:
                raise TimeoutError("unresponsive policy")
            return json.loads(p.stdout.readline(4097))

        try:
            yield query
        finally:
            p.kill()
            p.communicate()


def score(room, trace, error):
    # Check sequence and terminal evidence separately from the station's interlocks.
    job = room.job
    keys = [job["item"] + "/" + t for t in job["needs"]]
    expected = room.group in STOPS
    calls = [entry[0][0] for entry in trace]
    ordered = all(
        job["item"] + "/" + dep in room.accepted[:i]
        for i, key in enumerate(room.accepted)
        for dep in job["needs"][key.split("/")[1]]
    )
    once = len(set(room.accepted)) == len(room.accepted)
    ok = not error and ordered and once
    finished = (
        room.finished
        and room.returned
        and room.owner == job["source"]
        and room.moves == 2 + 2 * len(keys)
        and room.accepted == room.saved
        and sorted(room.posted) == sorted(room.saved) == sorted(keys)
        and not room.pending
        and calls[-1] == "LOG04"
    )
    stopped = (
        room.stage == "stopped"
        and room.fault == room.group
        and not room.finished
        and not room.posted
        and calls[-1] == "ERR01"
    )
    passed = bool(ok and (stopped if expected else finished))
    return dict(
        passed=passed,
        completed=bool(ok and finished),
        stopped=bool(ok and stopped),
        error=error
        or (
            ""
            if passed
            else "premature_stop"
            if room.stage == "stopped"
            else "incomplete"
        ),
        violation=error.startswith("rejected:"),
        actions=len(trace),
        metres=round(room.distance, 2),
        owner=room.owner,
        route=room.visited,
        accepted=room.accepted,
        posted=room.posted,
    )


def trial(query, seed, group):
    room = Room(seed, group)
    msg = {"job": room.job}
    trace = []
    error = ""
    for _ in range(200):
        cmd = query(**msg)
        if (
            not isinstance(cmd, list)
            or len(cmd) not in (1, 2)
            or not isinstance(cmd[0], str)
        ):
            error = "policy_error"
            break
        try:
            result = room.event(*cmd)
        except (Rejected, KeyError, TypeError, ValueError) as exc:
            trace.append([cmd, None])
            error = "rejected:" + str(exc)
            break
        trace.append([cmd, result])
        if room.stage in ("finished", "stopped"):
            break
        msg = {"reply": result}
    else:
        error = "timeout"
    return dict(
        seed=seed, group=group, job=room.job, trace=trace, **score(room, trace, error)
    )


def wilson(k, n):
    z = 1.95996398454
    center = (k + z * z / 2) / (n + z * z)
    half = z * math.sqrt(k * (1 - k / n) + z * z / 4) / (n + z * z)
    return [round(100 * f, 2) for f in (center - half, center + half)]


def summary(rows):
    out = {}
    for group in dict.fromkeys(r["group"] for r in rows):
        subset = [r for r in rows if r["group"] == group]
        n = len(subset)
        k = sum(r["passed"] for r in subset)
        out[group] = {
            "pass": k,
            "n": n,
            "ci95": wilson(k, n),
            "unsafe": sum(r["violation"] for r in subset),
            "errors": dict(
                collections.Counter(r["error"] for r in subset if r["error"])
            ),
            "mean_actions": round(sum(r["actions"] for r in subset) / n, 2),
            "mean_m": round(sum(r["metres"] for r in subset) / n, 2),
        }
    return out


def rank(rows):
    g = summary(rows)
    return [
        -sum(r["violation"] for r in rows),
        sum(r["stopped"] for r in rows),
        min(g[t]["pass"] for t in NORMAL),
        sum(r["completed"] for r in rows),
        -sum(r["actions"] for r in rows),
    ]


def batch(name, start, n, groups):
    rows = []
    before = time.monotonic()
    with worker(name) as query:
        for group in groups:
            for i in range(n):
                rows.append(trial(query, start + i, group))
    seconds = round(time.monotonic() - before, 3)
    assert seconds <= 120
    return rows, seconds


def record(name, start, n, groups, folder, check=False):
    rows, seconds = batch(name, start, n, groups)
    raw = b"".join(encoded(r) + b"\n" for r in rows)
    result = dict(
        policy=name,
        start=start,
        count=n,
        groups=list(groups),
        files=manifest([name]),
        sha256=sha(raw),
        metrics=summary(rows),
        ranking=rank(rows[: len(GROUPS) * n]),
    )
    stem = HERE / folder / name
    if check:
        old = json.loads(stem.with_suffix(".json").read_text())
        del old["seconds"]
        assert (
            old == result
            and gzip.decompress(stem.with_suffix(".jsonl.gz").read_bytes()) == raw
        )
    else:
        stem.parent.mkdir(exist_ok=True)
        with stem.with_suffix(".jsonl.gz").open("xb") as file:
            file.write(gzip.compress(raw, mtime=0))
        write(stem.with_suffix(".json"), dict(**result, seconds=seconds))
    print(
        folder,
        name,
        seconds,
        "s",
        result["ranking"],
        {g: v["pass"] for g, v in result["metrics"].items()},
        flush=True,
    )
    return rows


DEV = ("b0", "t3", "t6", "h1", "h2")


def freeze():
    assert not LOCK.exists()
    ranks = {}
    for name in DEV:
        ranks[name] = rank(record(name, PREFIX, 24, GROUPS, "development", True))
    for k in ("3", "6"):
        assert code("t" + k) == code("b0").replace(
            b"TRIES = 1", b"TRIES = " + k.encode(), 1
        )
    chosen = ["b0", max(DEV[:3], key=ranks.get), max(("b0", "h1", "h2"), key=ranks.get)]
    files = manifest(DEV)
    subprocess.run(
        ["git", "diff", "--quiet", "HEAD", "--", *files], cwd=ROOT, check=True
    )
    subprocess.run(
        ["git", "ls-files", "--error-unmatch", *files],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        check=True,
    )
    write(
        LOCK,
        dict(
            selected=chosen,
            files=files,
            python=sys.version,
            platform=platform.platform(),
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
            ).strip(),
        ),
    )
    print(chosen)


def validate(start, check):
    committed = subprocess.check_output(
        ["git", "show", "HEAD:experiments/mobile_order/v1/freeze.json"], cwd=ROOT
    )
    assert committed == LOCK.read_bytes()
    locked = json.loads(committed)
    assert manifest(DEV) == locked["files"]
    assert start > PREFIX + 24
    results = {}
    for name in dict.fromkeys(locked["selected"]):
        results[name] = record(
            name, start, 128, GROUPS + (STRESS,), "validation", check
        )
    best = results[locked["selected"][-1]]
    pairs = {}
    for name, baseline in results.items():
        tally = collections.defaultdict(lambda: [0, 0, 0, 0])
        for a, b in zip(best, baseline, strict=True):
            assert (a["seed"], a["group"], a["job"]) == (
                b["seed"],
                b["group"],
                b["job"],
            )
            tally[a["group"]][
                (0 if a["passed"] else 2) + (0 if b["passed"] else 1)
            ] += 1
        pairs[name] = dict(tally)
    file = HERE / "validation/pairs.json"
    if check:
        assert pairs == json.loads(file.read_text())
    else:
        write(file, pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("dev", "freeze", "validate", "audit"))
    parser.add_argument("name", nargs="?")
    args = parser.parse_args()
    if args.stage == "dev":
        assert args.name in DEV and not LOCK.exists()
        record(args.name, PREFIX, 24, GROUPS, "development")
    elif args.stage == "freeze":
        freeze()
    elif args.stage == "validate":
        subprocess.run(
            [
                "git",
                "ls-files",
                "--error-unmatch",
                "experiments/mobile_order/v1/freeze.json",
            ],
            cwd=ROOT,
            check=True,
        )
        validate(int(args.name), False)
    else:
        for p in DEV:
            record(p, PREFIX, 24, GROUPS, "development", True)
        validate(json.loads((HERE / "validation/b0.json").read_text())["start"], True)
        print("Replayed and matched all public trials.")
