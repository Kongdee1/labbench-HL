"""Regression for the NumPy method call in the frozen sandbox. Synthetic pixels only."""

import hashlib
from pathlib import Path
import sys

import numpy as np
import pytest

from experiments.dry_handoff.v1.isolation import isolated


@pytest.mark.parametrize("name", ["fixed", "p1", "p2"])
@pytest.mark.skipif(sys.platform != "darwin", reason="macOS worker")
def test_synthetic_first_reply(name):
    directory = Path("policies/dry_handoff")
    original = (directory / f"{name}.py").read_text()
    amended = directory / f"{name}_np.py"
    assert amended.read_text() == original.replace("u.mean()", "np.mean(u)").replace(
        "v.mean()", "np.mean(v)"
    )
    image = np.full((360, 640, 3), 255, dtype="uint8")
    image[:70, :60] = [220, 15, 10]
    image[150:161, 190:210] = [220, 15, 10]
    image[150:170, 290:310] = [10, 220, 220]
    with isolated(amended, hashlib.sha256(amended.read_bytes()).hexdigest()) as query:
        goal, _, status = query(0, (0.0,) * 5, image)
        assert status == "move" and np.isfinite(goal).all()
