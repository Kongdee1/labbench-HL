"""Supplemental sequential dispatch, independent of the three-cup score."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import random
import json
import gzip
import sys

from .. import study as st
from ..study import base, marked, meter, orders

HERE = Path(__file__).resolve().parent
FILES = [HERE / "study.py", HERE / "PROTOCOL.md", st.FREEZE]


def jobs():
    names = list(marked.blind.first.cases())[:6]
    pairs = [
        (name, mode, layout, orders.GROUPS[(i + j) % 3], "normal")
        for i, (_, name, mode) in enumerate(names)
        for j, layout in enumerate(marked.orders.LAYOUTS)
    ]
    for layout, mode in (
        ("door_block", "normal"),
        ("fixed", "persistent"),
        ("shift", "leak"),
    ):
        pairs.append(("ep15", "normal", layout, "water", mode))
    rng = random.Random("".join(map(base.digest, FILES)))
    return [(*case, *rng.sample(range(1000000, 2000000000), 3)) for case in pairs]


def run(job):
    name, wire, layout, group, mode, a, b, c = job
    expected = "P1" if layout == "door_block" else "liquid" if mode != "normal" else ""
    stages = {}
    p = stages["P0"] = marked.run(("marked", "P0", name, wire, a))
    end = p["result"]["log"][-1]
    stop = "P0"
    if (
        p["ok"]
        and end["closed"]
        and end["box_at"] == "home"
        and end["part_at"] == "rack"
    ):
        q = stages["P1"] = marked.run(("marked", "P1", "box", layout, b))
        stop = "P1"
        if (
            q["ok"]
            and q["result"]["closed"]
            and q["result"]["stages"]["return"]["dest"] == 0
        ):
            r = stages["liquid"] = st.worker((group, mode, 0.002, c))
            stop = "" if r["ok"] and r["closed"] else "liquid"
    closed = not stop
    return dict(
        job=job,
        stages=stages,
        closed=closed,
        stop=stop,
        ok=stop == expected and all(x["ok"] for x in stages.values()),
    )


def main(dest):
    inputs = st.inputs()
    if inputs != json.loads(st.FREEZE.read_text())["inputs"] or base.git(
        "status", "--porcelain", "--", *inputs["files"], *map(str, FILES)
    ):
        raise ValueError("unfrozen inputs")
    dest.mkdir(parents=True, exist_ok=False)
    base.write(
        dest / "meta.json",
        dict(
            jobs=jobs(),
            inputs=inputs,
            extra={str(p.relative_to(st.ROOT)): base.digest(p) for p in FILES},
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
            gz.write(
                (json.dumps(row, allow_nan=False, ensure_ascii=False) + "\n").encode()
            )
            summary.append({k: v for k, v in row.items() if k != "stages"})
            print(len(summary), summary[-1], flush=True)
    base.write(dest / "summary.json", summary)
    # Same opening at half step. Keep this separate from the predeclared draw.
    ref = st.read(st.HERE / "validation")[0]
    paired = st.worker((ref["group"], "half", 0.001, ref["seed"]))
    base.write(dest / "half.json", paired)
    # Nominal reruns on clean contact pieces for the five archived challenges.
    payload = meter.plans([0])
    station = meter.Station(payload["layout"])
    clean = {case["name"]: case for case in payload["runs"] if case["fault"] == "none"}
    legacy = []
    for old in st.residue()["legacy"]:
        if old["new"]["state"] == "clear":
            legacy.append(meter.audit(clean[old["name"]], station))
    base.write(dest / "clean.json", legacy)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
