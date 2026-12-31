"""Read-only historical checks on the two completed DH1 studies."""

from collections import Counter
import json
from pathlib import Path

import pytest

from experiments.dry_handoff.v1.physics import sample
from experiments.dry_handoff.v1.run import D
from experiments.dry_handoff.v1.summarize import compare, group, load, stats


def test_frozen_sets_are_disjoint_and_balanced():
    used = set()
    for d, dev, test in [(D, 12, 144), (D / "vision", 12, 174)]:
        for stage, n in [("dev", dev), ("validation", test)]:
            plan = json.loads((d / f"{stage}.json").read_text())
            seeds = {c["seed"] for c in plan.values()}
            assert len(seeds) == len(plan) == n and not seeds & used
            used.update(seeds)
            if stage == "validation":
                for label in {k.split("-")[0] for k in plan}:
                    starts = Counter(
                        c["start"] for k, c in plan.items() if k.startswith(label + "-")
                    )
                    assert starts["A"] == starts["B"]
            for key, case in plan.items():
                if key.startswith("dim-"):
                    assert 0.36 <= sample(**case).contrast <= 0.40


def test_release_then_retrieval_and_separate_refusal():
    def frozen(base, name):
        return load(base, Path(), "validation", name, False)

    first = frozen(D, "h1")
    v = stats("validation", "h1", "vision", group(first, "vision"))
    assert (v["first"], v["retrieval"], v["passed"]) == ("27/30", "26/27", 26)
    old = frozen(D / "vision", "h1")
    new = frozen(D / "vision", "h2")
    diff = compare("dim", new, old)
    assert (diff["won"], diff["lost"], diff["tied"]) == (13, 0, 17)
    assert compare("main", new, old)["tied"] == 90
    for r in new:
        assert r["ok"]
        if r["group"] in ("occupied", "wrong"):
            assert len(r["legs"]) == 1 and r["legs"][0]["moves"] == 0
            assert r["legs"][0]["status"] == r["group"]
        else:
            assert {leg["direction"] for leg in r["legs"]} == {"AB", "BA"}
    old[0]["seed"] += 1
    with pytest.raises(ValueError):
        compare("main", new, old)
