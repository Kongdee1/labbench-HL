"""Linux sandbox: three layers, each proved in a child process.

Every check runs in a subprocess. A test that sandboxed the test runner itself
would take the rest of the suite down with it.
"""

import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

linux = pytest.mark.skipif(sys.platform != "linux", reason="Linux sandbox")
ROOT = Path(__file__).resolve().parents[1]


def child(body, **env):
    source = textwrap.dedent(f"""
        import sys
        sys.path.insert(0, {str(ROOT)!r})
        from benchmark import sandbox_linux
        {textwrap.indent(textwrap.dedent(body), " " * 8).strip()}
    """)
    return subprocess.run(
        [sys.executable, "-I", "-B", "-c", source],
        capture_output=True,
        text=True,
        timeout=60,
        env={"PATH": "/usr/bin:/bin", **env},
    )


@linux
def test_every_layer_holds_after_restrict():
    done = child("""
        sandbox_linux.restrict_linux()
        import os, socket
        for attempt in (
            lambda: open("/etc/hostname"),
            lambda: open("/tmp/sandbox-marker", "w"),
            lambda: os.listdir("/"),
            lambda: socket.socket().connect(("127.0.0.1", 9)),
            lambda: os.fork(),
            lambda: os.execv("/bin/true", ["true"]),
        ):
            try:
                attempt()
            except PermissionError:
                continue
            raise AssertionError("not denied")
        print("sum", sum(range(1000)))
    """)
    assert done.returncode == 0, done.stderr
    assert "sum 499500" in done.stdout
    assert not Path("/tmp/sandbox-marker").exists()


@linux
def test_datagrams_have_no_route_either():
    """Landlock covers TCP only. The datagram check is what proves the namespace."""
    done = child("""
        sandbox_linux.enter_namespaces()
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.sendto(b"x", ("203.0.113.1", 9))
            except OSError as e:
                print("denied", e.errno)
            else:
                raise AssertionError("datagram left the namespace")
    """)
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("denied")


@linux
def test_checks_fail_closed_on_an_unrestricted_process():
    done = child("""
        try:
            sandbox_linux._verify()
        except RuntimeError as e:
            print("raised", e)
        else:
            raise AssertionError("verified an unrestricted process")
    """)
    assert done.returncode == 0, done.stderr
    assert "failed to deny reads" in done.stdout


@linux
def test_namespaces_refuse_a_threaded_process():
    """The kernel refuses a user namespace once a library has started threads."""
    done = child("""
        import threading, time
        stop = threading.Event()
        threading.Thread(target=stop.wait, daemon=True).start()
        while sandbox_linux.threads() < 2:
            time.sleep(0.01)
        try:
            sandbox_linux.enter_namespaces()
        except RuntimeError as e:
            print("refused", e)
        else:
            raise AssertionError("unshared while threaded")
    """)
    assert done.returncode == 0, done.stderr
    assert "single thread" in done.stdout


@linux
def test_entering_twice_is_harmless():
    done = child("""
        sandbox_linux.enter_namespaces()
        sandbox_linux.enter_namespaces()
        print("ok")
    """)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


@linux
def test_thread_count_comes_from_the_kernel():
    done = child("""
        before = sandbox_linux.threads()
        import threading, time
        stop = threading.Event()
        threading.Thread(target=stop.wait, daemon=True).start()
        time.sleep(0.05)
        print(before, sandbox_linux.threads())
        stop.set()
    """)
    assert done.returncode == 0, done.stderr
    before, after = done.stdout.split()
    assert int(before) == 1 and int(after) >= 2


@linux
def test_a_frozen_policy_runs_isolated_and_leaves_nothing_behind(tmp_path):
    """The Linux twin of the macOS isolation contract test."""
    import numpy as np

    from benchmark.isolation import FrozenPolicy
    from benchmark.isolation_linux import isolated_for
    from labbench.api import Action, Sensors

    marker = tmp_path / "marker"
    repo_file = ROOT / "labbench" / "sim.py"
    source = f"""
import os, socket, sys
assert not os.getenv("HOME")
assert "mujoco" not in sys.modules
assert "labbench.sim" not in sys.modules
for attempt in (
    lambda: open({str(repo_file)!r}),
    lambda: open({str(marker)!r}, "w"),
    lambda: socket.socket().connect(("127.0.0.1", 12345)),
    lambda: os.fork(),
    lambda: os.listdir("/"),
):
    try:
        attempt()
    except PermissionError:
        continue
    raise AssertionError
def act(obs):
    assert type(obs) is Sensors and not hasattr(obs, "objects")
    assert obs.time_s == 1.25 and obs.rgb.shape == (480, 640, 3)
    assert not obs.rgb.flags.writeable and np.max(obs.rgb) == 0
    return Action(x=obs.joints_m[0])
"""
    obs = Sensors(
        1.25,
        (0.02, 0.0, 0.0, 0.0, 0.0),
        (0.0,) * 5,
        np.zeros((480, 640, 3), dtype=np.uint8),
    )
    with isolated_for(FrozenPolicy(source.encode())) as act:
        assert act(obs) == Action(x=0.02)
        with pytest.raises(ValueError):
            act(object())
    assert not marker.exists()


def test_the_linux_sandbox_refuses_a_foreign_host(monkeypatch):
    from benchmark.isolation import FrozenPolicy
    from benchmark.isolation_linux import isolated_linux

    monkeypatch.setattr(sys, "platform", "other")
    with pytest.raises(RuntimeError):
        with isolated_linux(FrozenPolicy(b"")):
            pass


def test_pinned_infrastructure_is_untouched():
    """Frozen validation records pin these files. New platforms get new files."""
    import hashlib
    import json

    lock = json.loads((ROOT / "validation" / "t01_r5" / "freeze.json").read_text())
    pinned = lock["infrastructure_sha256"]
    assert "benchmark/isolation.py" in pinned and "benchmark/worker.py" in pinned
    for path, digest in pinned.items():
        actual = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        assert actual == digest, path
