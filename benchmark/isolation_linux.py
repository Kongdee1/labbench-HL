"""One fail-closed Linux sandbox per episode, with the same wire protocol.

`benchmark/isolation.py` is pinned by sha256 in frozen validation records
(validation/t01, validation/t01_r5, experiments/p0/v1), so it is not edited.
This module reuses its policy, hash check and reply handling unchanged, and only
starts a different child: `worker_linux.py` instead of `worker.py`.

Use `isolated_for(policy)` to get whichever sandbox this host supports.
"""

import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from benchmark.isolation import FrozenPolicy, RemotePolicy, isolated, receive

WORKER = Path(__file__).with_name("worker_linux.py").resolve()


@contextmanager
def isolated_linux(policy: FrozenPolicy):
    if sys.platform != "linux":
        raise RuntimeError("Linux sandbox on a non-Linux host. No fallback.")
    parent, child = socket.socketpair()
    with parent, child, tempfile.TemporaryDirectory() as empty:
        process = subprocess.Popen(
            [sys.executable, "-IB", str(WORKER)],
            stdin=child,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=empty,
            env={},
            close_fds=True,
        )
        child.close()
        try:
            try:
                if receive(parent, 1, time.monotonic() + 10) != b"R":
                    raise ConnectionError
            except OSError as exc:
                raise RuntimeError("Sandbox did not confirm isolation") from exc
            parent.settimeout(2)
            parent.sendall(len(policy.source).to_bytes(4, "big") + policy.source)
            if receive(parent, 1, time.monotonic() + 2) != b"A":
                raise ConnectionError("Policy failed to start")
            yield RemotePolicy(parent)
        finally:
            process.kill()
            process.wait()


def isolated_for(policy: FrozenPolicy):
    """Pick the sandbox for this host. Never an unrestricted fallback."""
    if sys.platform == "linux":
        return isolated_linux(policy)
    return isolated(policy)
