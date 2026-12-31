"""Regression tests for the versioned P1 experiment. Paths are local to its archive."""

import base64
import csv
import gzip
import io
import json
import math
from pathlib import Path

import pytest
from PIL import Image

HERE = Path(__file__).resolve().parents[1] / "experiments/t03_precision"


@pytest.fixture(autouse=True)
def local_modules(monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))


def test_display_contract():
    from panel import read
    from plant import display

    for pose in ((2, 1, 255), (12, 8, 155)):

        def see(vals, stable=True, valid=True):
            return read(display(vals, stable, valid, pose).tobytes())

        for value in [0, 1234500, 678900, 987600, 543200, 1000000]:
            assert see([value] * 3) == value
        assert see([1000, 1100, 900]) == 1000
        assert see([0, 0, None]) == "reject"
        assert see([1000, 1000, 4000]) == "reject"
        assert see([1000] * 3, stable=False) == "wait"
        assert see([1000] * 3, valid=False) == "reject"


def test_transfer_and_bounds():
    from plant import Fixture, sample

    env = Fixture(sample("water", 924))
    assert env.advance(100000) is None
    while not env.stable:
        env.advance(0)
    before = env.ledger.inside_target
    assert env.advance(-1000) is None
    assert env.waste + env.ledger.inside_target == before
    assert env.advance(-1000) == "invalid_return"
    dust = Fixture(sample("beads", 924))
    assert dust.advance(-1) == "invalid_return"
    for _ in range(8):
        while not dust.stable:
            dust.advance(0)
        assert dust.advance(1000) is None
    assert dust.advance(1000) == "budget"


def test_exact_bound_near_cutoff():
    from analyze import lower

    assert lower(0, 10) == 0
    assert lower(5000, 5000) == pytest.approx(0.01 ** (1 / 5000))
    p = lower(4966, 5000)
    assert p < 0.99 < lower(4967, 5000)
    assert math.fsum(
        math.comb(5000, j) * (1 - p) ** j * p ** (5000 - j) for j in range(35)
    ) == pytest.approx(0.01, abs=1e-10)


def test_frozen_rgb_outputs():
    from evaluate import frozen, policies

    policy = policies(frozen())["adaptive"]
    for saved in json.loads((HERE / "examples.json").read_text()):
        step = policy(saved["target"], saved["water"])
        for f in saved["frames"]:
            img = Image.open(io.BytesIO(base64.b64decode(f["png"])))
            assert img.mode == "RGB" and img.size == (76, 60)
            assert step(img.tobytes()) == f["act"]


def test_no_seed_overlap_or_missing_arms():
    from develop import scenes
    from evaluate import scene_at, GROUPS, FAULTS

    seeds = {s.seed for s in scenes()}
    root = json.loads((HERE / "manifest.json").read_text())["root"]
    for name, groups, size, arms in (
        ("test", GROUPS, 5000, ("once", "proportional", "adaptive")),
        ("faults", FAULTS, 200, ("adaptive",)),
    ):
        with gzip.open(HERE / f"archive/{name}.csv.gz", "rt") as file:
            rows = csv.DictReader(file)
            for group in groups:
                for idx in range(size):
                    scene = scene_at(root, group, idx)
                    assert scene.seed not in seeds
                    seeds.add(scene.seed)
                    for arm in arms:
                        row = next(rows)
                        assert (row["group"], int(row["index"]), row["arm"]) == (
                            group,
                            idx,
                            arm,
                        )
                        assert (
                            int(row["target"]) == scene.target
                            and int(row["water"]) == scene.water
                        )
            assert next(rows, None) is None
