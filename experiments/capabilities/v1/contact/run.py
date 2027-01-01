"""Frozen DOCK01 against the original markers on unmodified P0 physical fixtures."""

from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from contextlib import nullcontext
import json
import platform
import sys
from pathlib import Path

from experiments.p0.v1.bench import NAMES, development, rack, fingerprint
from experiments.p0.v1.policies import markers
from ..run import checked
from ..study import CANDIDATES, channel, encode, sha, read, percentile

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
    for original, candidate in zip(
        *([q for q in rows if q["version"] == v] for v in VERSIONS), strict=True
    ):
        assert (original["seed"], original["name"], original["readings"]) == (
            candidate["seed"],
            candidate["name"],
            candidate["readings"],
        )
        score[
            "both"
            if original["ok"] and candidate["ok"]
            else "markers"
            if original["ok"]
            else "c7"
            if candidate["ok"]
            else "neither"
        ] += 1
    return dict(out, paired=dict(score), sha256=sha(encode(rows)))


def common_legs(rows):
    """Descriptive comparison on identical successful round trips only."""
    passed = {
        name: {
            (r["name"], r["seed"]): r for r in rows if r["version"] == name and r["ok"]
        }
        for name in VERSIONS
    }
    common = set.intersection(*(set(d) for d in passed.values()))
    out = {}
    for name, items in passed.items():
        legs = [leg for key in sorted(common) for leg in items[key]["legs"]]
        out[name] = dict(
            legs=len(legs),
            p95_mm=percentile([r["error_mm"] for r in legs], 0.95),
            max_wrist_N=max(r["peak_N"] for r in legs),
        )
    return out


def main():
    if not __debug__ or sys.argv[1:] != ["--audit"]:
        raise SystemExit("For a read-only replay use --audit with assertions enabled")
    assert checked() == "c7" and len(NAMES) == 6
    frozen = read(START)
    audit = read(D / "replay.json")
    # The original driver and the read-only replay have distinct hashes. The
    # policy, plant, dependencies, protocol, start and raw outputs must match.
    assert sha(START.read_bytes()) == audit["start_sha256"] and frozen["count"] == COUNT
    expected = frozen["inputs"]
    current = json.loads(encode(manifest()))
    assert current["files"].pop("run.py") == audit["reader_sha256"]
    assert expected["files"].pop("run.py") == audit["original_sha256"]
    assert current == expected
    specs = [
        (seed, v)
        for seed in range(frozen["start"], frozen["start"] + COUNT)
        for v in VERSIONS
    ]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = [row for block in pool.map(simulate, specs) for row in block]
    rows = json.loads(json.dumps(rows, default=lambda x: x.item(), allow_nan=False))
    report = summary(rows)
    assert rows == read(D / "trials.json") and report == read(D / "report.json")
    assert common_legs(rows) == audit["common_legs"]
    print(report, audit["common_legs"])


if __name__ == "__main__":
    main()
