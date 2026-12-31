"""Station-level public draw using the revised empty-box and trace controllers."""

from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
import random
import sys
from unittest.mock import patch

from ..series import recheck
from ..trace import study as trace
from ..study import base, instruments, orders, ROOT, inputs, FREEZE

HERE = Path(__file__).resolve().parent
FILES = list(
    dict.fromkeys(
        [
            *recheck.FILES,
            *trace.FILES,
            HERE / "study.py",
            HERE / "PROTOCOL.md",
            trace.HERE / "validation/levels.json",
        ]
    )
)


def jobs():
    normal = [
        r[:5] for r in recheck.jobs(False) if r[2] != "door_block" and r[4] == "normal"
    ]
    plans = normal + [["ep15", "normal", "fixed", g, "trace"] for g in orders.GROUPS]
    plans.append(["ep15", "normal", "door_block", "water", "normal"])
    plans.extend(["ep15", "normal", "fixed", "water", f] for f in orders.FAULTS)
    rng = random.Random("".join(map(base.digest, FILES)))
    return [case + rng.sample(range(1000000, 2000000000), 3) for case in plans]


def fixture(seed, item, amount, mode):
    return trace.clean(seed, item, 0.003 if amount else 0, mode)


def run(job):
    recover = job[4] == "trace"
    # Dispatch has the same normal release condition when a path was replaced.
    with patch.object(instruments, "clean", fixture):
        row = recheck.run(job)
    if recover:
        liquid = row["stages"].get("liquid", {})
        row["ok"] = bool(row["closed"] and liquid.get("ok"))
    return row


def audit(row):
    job = row["job"]
    stages = row["stages"]
    layout, mode = job[2], job[4]
    expected = (
        "P1" if layout == "door_block" else "liquid" if mode in orders.FAULTS else ""
    )
    if (
        row["closed"] != (not expected)
        or row["stop"] != expected
        or not all(r["ok"] for r in stages.values())
    ):
        return False
    if list(stages) != (["P0", "P1"] if expected == "P1" else ["P0", "P1", "liquid"]):
        return False
    if [r["seed"] for r in stages.values()] != job[5 : 5 + len(stages)]:
        return False
    p = stages["P0"]["result"]
    q = stages["P1"]["result"]
    if (
        p["violations"]
        or not p["log"][-1]["closed"]
        or not recheck.marked.orders.audit(q, layout)
    ):
        return False
    if expected == "P1":
        return q["stop"] == "device" and not q["closed"]
    r = stages["liquid"]
    if (
        not recheck.home(q["stages"])
        or (r["group"], r["mode"]) != (job[3], mode)
        or not recheck.st.status(r)
    ):
        return False
    screens = [e for e in r["log"] if e["action"] == "screen"]
    for event in screens:
        clean = event["clean"]
        for i, s in enumerate(clean["samples"]):
            tag = f'B{r["seed"]}-{event["i"]}-path-{i}'
            if (
                s["state"] != trace.classify(s["batch"], tag)
                or s["report"] != s["batch"][0]
            ):
                return False
        if event["ok"] != (clean["samples"][-1]["state"] == "clear"):
            return False
    if mode in ("trace", "persistent"):
        clean = screens[0 if mode == "trace" else 1]["clean"]
        return clean["isolated_mg"] == 0.003 and [
            s["state"] for s in clean["samples"]
        ] == ["replace", "clear" if mode == "trace" else "replace"]
    return True


def main(dest):
    info = inputs()
    if info != json.loads(FREEZE.read_text())["inputs"] or base.git(
        "status", "--porcelain", "--", *info["files"], *map(str, FILES)
    ):
        raise ValueError("unfrozen inputs")
    dest.mkdir(parents=True, exist_ok=False)
    base.write(
        dest / "meta.json",
        dict(
            jobs=jobs(),
            inputs=info,
            extra={str(p.relative_to(ROOT)): base.digest(p) for p in FILES},
            commit=base.git("rev-parse", "HEAD"),
        ),
    )
    summary = []
    with (
        ProcessPoolExecutor(6) as pool,
        (dest / "rows.jsonl.gz").open("xb") as f,
        gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as gz,
    ):
        for row in pool.map(run, jobs()):
            row["verified"] = audit(row)
            gz.write(
                (json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n").encode()
            )
            r = row["stages"].get("liquid", {})
            summary.append(
                dict(
                    job=row["job"],
                    closed=row["closed"],
                    verified=row["verified"],
                    stop=row["stop"],
                    stage=r.get("stop"),
                    liquid_s=r.get("seconds"),
                )
            )
            print(len(summary), summary[-1], flush=True)
    base.write(dest / "summary.json", summary)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
