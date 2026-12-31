"""Independent DH1 fixtures. Never used to generate actions for development."""

import hashlib
import sys

import numpy as np
import pytest

from experiments.dry_handoff.v1.physics import HOME, SPEED, DT, ramp, create, sample
from experiments.dry_handoff.v1.judge import A, B, C, COLLISION, LEFT, RIGHT, evaluate
from experiments.dry_handoff.v1.isolation import isolated


def fixture():
    s = sample(1, "nominal", "A")
    q = np.zeros((1000, 12))
    q[:, :5] = [-0.2, 0, 0.07, 0.035, 0.035]
    q[:, 5:7] = s.seats["A"]
    q[:, 7] = 0.014
    q[:, 8] = 1
    q[40:315, 7] = 0.055
    q[246:, 5:7] = s.seats["B"]
    flags = np.full(len(q), B, dtype="uint8")
    flags[:40] = A
    flags[40:315] = LEFT | RIGHT
    return s, q, np.zeros((len(q), 6)), flags


@pytest.mark.parametrize(
    "error",
    [
        "ok",
        "low",
        "yaw",
        "held",
        "misseat",
        "desk",
        "drop",
        "collision",
        "slide",
        "park",
        "unstable",
        "swapped",
    ],
)
def test_scoring(error):
    s, q, v, f = fixture()
    if error == "low":
        q[40:315, 7] = 0.026
    if error == "yaw":
        q[-1, 8:12] = [0.98, 0, 0, 0.199]
    if error == "held":
        f[-1] |= RIGHT
    if error == "misseat":
        q[315:, 5] += 0.008
    if error == "desk":
        f[317] = C
    if error == "drop":
        f[255] = 0
    if error == "slide":
        f[225:245] = LEFT
    if error == "collision":
        f[111] |= COLLISION
    if error == "park":
        q[-2, 0] = -0.199
    if error == "unstable":
        v[-310, 0] = 0.01
    if error == "swapped":
        q[315:, 5:7] = s.seats["C"]
    r = evaluate(s, "A", "B", "done", 9, q, v, f)
    assert r["ok"] == (error == "ok")


@pytest.mark.parametrize("group", ["occupied", "wrong"])
def test_explicit_refusal(group):
    s, q, v, f = fixture()
    s.group = group

    def score(status, n):
        return evaluate(s, "A", "B", status, int(n > 1), q[:n], v[:n], f[:n])["ok"]

    assert score(group, 1)
    assert not score(group, 2)
    assert not score("timeout", 1)
    assert not score("done", 1)


def test_motion_and_box():
    end = np.array([0.22, 0.12, 0.010, 0.032])
    u = ramp(HOME, end, 0.2)
    full = np.column_stack([u[:, :3], 2 * u[:, 3]])
    assert np.all(abs(np.diff(np.vstack([HOME, full]), axis=0)) <= SPEED * DT + 1.0e-12)
    np.testing.assert_allclose(full[-1], end)
    for invalid in [np.nan, 0.25, -0.001]:
        with pytest.raises(ValueError):
            ramp(HOME, np.array([0, 0, invalid, 0.04]), 0)
    s = sample(100, "bystander", "B")
    m, d = create(s)
    assert m.nq == 19
    np.testing.assert_allclose(m.geom("target").size * 2, [0.035, 0.050, 0.020])
    np.testing.assert_allclose(d.body("other").xpos[:2], s.seats["C"], atol=1e-6)
    np.testing.assert_allclose(d.body("z").xpos, HOME[:3] + s.offset, atol=1e-10)
    assert abs(d.body("target").xpos[2] - 0.014) < 0.0001


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS worker")
def test_sandbox(tmp_path):
    path = tmp_path / "isolated.py"
    path.write_text("""def act(obs):
    assert 'open' not in __builtins__ and '__import__' not in __builtins__
    assert obs.rgb.shape == (360,640,3) and not any(obs.forces_n)
    return Action(), 0., 'occupied'
""")
    with pytest.raises(ValueError, match="hash"):
        with isolated(path, "bad"):
            pass
    with isolated(path, hashlib.sha256(path.read_bytes()).hexdigest()) as policy:
        assert (
            policy(0, (0.0,) * 5, np.zeros((360, 640, 3), dtype="uint8"))[2]
            == "occupied"
        )
