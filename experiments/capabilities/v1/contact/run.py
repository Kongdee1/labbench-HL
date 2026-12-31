"""Frozen DOCK01 against the original markers on unmodified P0 physical fixtures."""

from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from contextlib import nullcontext
import json
import platform
import secrets
import sys
from pathlib import Path

from experiments.p0.v1.bench import NAMES, development, rack, fingerprint
from experiments.p0.v1.policies import markers
from ..run import checked, git
from ..study import CANDIDATES, channel, encode, sha, write, read, percentile

D = Path(__file__).resolve().parent
START = D / "start.json"
VERSIONS = ("markers", "c7")
COUNT = 8


def simulate(args):
    seed, name = args

    def register(frames):
        out = step("DOCK01", dict(reads=frames, reference=[0, 0]))
        if "error" in out:
            raise ValueError(out)
        return out.get("change", {}).get("center")

    with (
        development(),
        channel(CANDIDATES[name]) if name == "c7" else nullcontext() as step,
    ):
        fn = register if name == "c7" else markers.register
        return [
            dict(
                name=part, seed=seed, version=name, **rack.cycle(part, seed, fn, 0.001)
            )
            for part in NAMES
        ]


def manifest():
    return dict(
        fixture=fingerprint(("receipt", "settle", "markers")),
        python=platform.python_version(),
        dt=0.001,
        agent=read(D.parent / "freeze.json")["snapshot"]["policies"]["c7"],
        files={p.name: sha(p.read_bytes()) for p in (D / "run.py", D / "PROTOCOL.md")},
    )


def summary(rows):
    out = {}
    for version in VERSIONS:
        items = [r for r in rows if r["version"] == version]
        legs = [leg for r in items if r["ok"] for leg in r["legs"]]
        out[version] = dict(
            n=len(items),
            outcomes=dict(Counter(r["reason"] for r in items)),
            legs=len(legs),
            p95_mm=percentile([r["error_mm"] for r in legs], 0.95) if legs else None,
            max_wrist_N=max((r["peak_N"] for r in legs), default=None),
        )
    score = Counter()
    for l, r in zip(
        *([q for q in rows if q["version"] == v] for v in VERSIONS), strict=True
    ):
        assert (l["seed"], l["name"], l["readings"]) == (
            r["seed"],
            r["name"],
            r["readings"],
        )
        score[
            "both"
            if l["ok"] and r["ok"]
            else "markers"
            if l["ok"]
            else "c7"
            if r["ok"]
            else "neither"
        ] += 1
    return dict(out, paired=dict(score), sha256=sha(encode(rows)))


def main(replay):
    assert checked() == "c7" and len(NAMES) == 6
    if not START.exists():
        assert not replay and not git("status", "--porcelain", "--", str(D))
        write(
            START,
            dict(
                start=1_000_000_000 + secrets.randbelow(900_000_000),
                count=COUNT,
                commit=git("rev-parse", "HEAD"),
                inputs=manifest(),
            ),
        )
    frozen = read(START)
    assert (
        frozen["inputs"] == json.loads(encode(manifest())) and frozen["count"] == COUNT
    )
    specs = [
        (seed, v)
        for seed in range(frozen["start"], frozen["start"] + COUNT)
        for v in VERSIONS
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [row for block in pool.map(simulate, specs) for row in block]
    rows = json.loads(json.dumps(rows, default=lambda x: x.item(), allow_nan=False))
    report = summary(rows)
    for filename, data in [("trials.json", rows), ("report.json", report)]:
        if replay or (D / filename).exists():
            assert data == read(D / filename)
        else:
            write(D / filename, data)
    print(report)


if __name__ == "__main__":
    main("--audit" in sys.argv)
