"""Additional screening experiment. The policy sees only instrument packets."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean
from unittest.mock import patch
import json
import random
import gzip
import sys

from .. import study as st
from ..study import base, instruments, policy

HERE = Path(__file__).resolve().parent
FILES = [
    HERE / "study.py",
    HERE / "PROTOCOL.md",
    st.FREEZE,
    st.HERE / "validation/residue.json",
]
CASES = (
    ("normal", 0),
    ("trace", 0.003),
    ("trace", 0.04),
    ("persistent", 0.003),
    ("certificate", 0),
    ("sensor", 0),
)


def classify(packets, tag):
    if len(packets) != 16:
        return "incomplete"
    states = [policy.screening(p, tag) for p in packets]
    for x in states:
        if x not in ("clear", "replace"):
            return x
    delta = mean(mean(p["readings"]) - p["blank"] for p in packets)
    return "replace" if "replace" in states or delta >= 0.0015 else "clear"


def samples(seed, tag, mg, mode="", used=False):
    return [instruments.inspect(f"{seed}/{i}", tag, mg, mode, used) for i in range(16)]


def clean(seed, item, amount, mode):
    records = []
    isolated = 0
    for i in range(2):
        tag = f"{item}-path-{i}"
        packets = samples(seed, tag, amount, mode, i == 0 and mode == "previous")
        result = classify(packets, tag)
        records.append(dict(report=packets[0], batch=packets, state=result))
        if result != "replace" or i:
            break
        isolated = amount
        amount = amount if mode == "persistent" else 0
    return dict(
        samples=records,
        isolated_mg=isolated,
        remaining_mg=amount,
        seconds=round(19.2 * len(records) + 3 * i, 2),
        state=result,
        tag=tag,
    )


def run(job):
    seed, mode, level = job

    def fixture(seed, item, mg, fault):
        return clean(seed, item, level if mg else 0, fault)

    with patch.object(instruments, "clean", fixture):
        row = st.worker(("water", mode, 0.002, seed))
    row["challenge_mg"] = level
    return row


def compare(pair):
    level, seed = pair
    old = new = 0
    for i in range(1000):
        packets = samples(seed + i, "control", level)
        old += policy.screening(packets[0], "control") != "clear"
        new += classify(packets, "control") != "clear"
    return dict(mg=level, n=1000, first_seed=seed, old=old, new=new)


def main(dest):
    inputs = st.inputs()
    if inputs != json.loads(st.FREEZE.read_text())["inputs"] or base.git(
        "status", "--porcelain", "--", *inputs["files"], *map(str, FILES)
    ):
        raise ValueError("unfrozen inputs")
    rng = random.Random("".join(map(base.digest, FILES)))
    jobs = [(rng.randrange(1000000, 2000000000), *case) for case in CASES]
    seed = rng.randrange(1000000, 2000000000)
    levels = [(mg, seed) for mg in (0, 0.001, 0.002, 0.003, 0.005, 0.01, 0.015, 0.04)]
    dest.mkdir(parents=True, exist_ok=False)
    base.write(
        dest / "meta.json",
        dict(
            jobs=jobs,
            inputs=inputs,
            extra={str(p.relative_to(st.ROOT)): base.digest(p) for p in FILES},
            commit=base.git("rev-parse", "HEAD"),
        ),
    )
    with ProcessPoolExecutor(6) as pool:
        readings = list(pool.map(compare, levels))
        # A fixed offset on the sample channel alone leaves the standards intact.
        bias = 0
        for i in range(1000):
            packets = samples(seed + i, "control", 0.003)
            for p in packets:
                p["readings"] = [round(x - 0.003, 3) for x in p["readings"]]
            bias += classify(packets, "control") != "clear"
        base.write(
            dest / "levels.json",
            dict(levels=readings, negative_bias_mg=0.003, rejected_with_bias=bias),
        )
        rows = list(pool.map(run, jobs))
        (dest / "rows.jsonl.gz").write_bytes(
            gzip.compress(
                ("".join(json.dumps(r, allow_nan=False) + "\n" for r in rows)).encode(),
                mtime=0,
            )
        )
        base.write(
            dest / "summary.json",
            [{k: v for k, v in r.items() if k != "log"} for r in rows],
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
