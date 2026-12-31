import sys
from pathlib import Path

import numpy as np
import pytest

from benchmark.isolation import FrozenPolicy, isolated
from benchmark.runner import replay, rollout
from labbench.api import Action, Sensors

mac = pytest.mark.skipif(sys.platform != "darwin", reason="macOS sandbox required")
OBS = Sensors(
    1.25,
    (0.02, 0.0, 0.0, 0.0, 0.0),
    (0.0,) * 5,
    np.zeros((480, 640, 3), dtype=np.uint8),
)


def test_hash_covers_executed_bytes(tmp_path):
    file = tmp_path / "candidate.py"
    file.write_bytes(b"v=1")
    policy = FrozenPolicy.load(file, FrozenPolicy(b"v=1").sha256)
    file.write_bytes(b"v=2")
    with pytest.raises(ValueError):
        FrozenPolicy.load(file, policy.sha256)
    assert policy.source == b"v=1"


def test_no_silent_fallback(monkeypatch):
    monkeypatch.setattr(sys, "platform", "other")
    with pytest.raises(RuntimeError):
        with isolated(FrozenPolicy(b"")):
            pass


@mac
def test_sensor_contract_and_isolation(tmp_path):
    marker = tmp_path / "marker"
    repo = Path(__file__).resolve().parents[1]
    source = f"""
import sys, os, socket
assert not os.getenv("HOME")
assert "mujoco" not in sys.modules
assert "benchmark.t01" not in sys.modules
assert "labbench.sim" not in sys.modules
for attempt in (
    lambda: open({str(repo/'labbench/sim.py')!r}),
    lambda: open({str(marker)!r},'w'),
    lambda: socket.socket().connect(('127.0.0.1',12345)),
    lambda: os.fork(),
):
    try:
        attempt()
    except PermissionError:
        continue
    raise AssertionError
def act(obs):
    assert type(obs) is Sensors and not hasattr(obs,'objects')
    assert obs.time_s == 1.25 and obs.rgb.shape == (480,640,3)
    assert not obs.rgb.flags.writeable and np.max(obs.rgb) == 0
    return Action(x=obs.joints_m[0])
"""
    with isolated(FrozenPolicy(source.encode())) as act:
        assert act(OBS) == Action(x=0.02)
        with pytest.raises(ValueError):
            act(object())
    assert not marker.exists()


@mac
@pytest.mark.parametrize(
    "code,reason",
    [
        ("return Action(gap=.08)", "invalid_action"),
        ("return Action(x=math.nan)", "invalid_action"),
        ("return {'success':True}", "policy_error"),
        ("while True: pass", "policy_timeout"),
    ],
)
def test_violation_cannot_advance_or_claim_success(code, reason, tmp_path):
    policy = FrozenPolicy(f"def act(obs):\n    {code}".encode())
    output = tmp_path / "trial"
    rollout(policy, 3, output)
    result = replay(output / "trace.json.gz")
    assert result.steps == 0 and not result.success
    assert result.violations == (reason,)
