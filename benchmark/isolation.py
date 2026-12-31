"""One fail-closed, local macOS sandbox per episode. Never unpickle replies."""

import hashlib
import socket
import struct
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from labbench.api import Action, Sensors


@dataclass(frozen=True, slots=True)
class FrozenPolicy:
    source: bytes

    @property
    def sha256(self):
        return hashlib.sha256(self.source).hexdigest()

    @classmethod
    def load(cls, path: Path, expected_sha256: str):
        policy = cls(path.read_bytes())
        if policy.sha256 != expected_sha256:
            raise ValueError("Policy hash mismatch")
        return policy


def receive(channel, size, deadline):
    reply = bytearray()
    while len(reply) < size:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        channel.settimeout(remaining)
        part = channel.recv(size - len(reply))
        if not part:
            raise ConnectionError("Policy exited")
        reply.extend(part)
    return reply


class RemotePolicy:
    def __init__(self, channel):
        self.channel = channel

    def __call__(self, obs: Sensors) -> Action:
        if (
            type(obs) is not Sensors
            or obs.rgb is None
            or obs.rgb.shape != (480, 640, 3)
            or obs.rgb.dtype != "uint8"
        ):
            raise ValueError("Expected full public Sensors")
        deadline = time.monotonic() + 1
        self.channel.settimeout(1)
        self.channel.sendall(
            struct.pack("!11d", obs.time_s, *obs.joints_m, *obs.forces_n)
        )
        self.channel.sendall(memoryview(obs.rgb).cast("B"))
        return Action(*struct.unpack("!4d", receive(self.channel, 32, deadline)))


@contextmanager
def isolated(policy: FrozenPolicy):
    if sys.platform != "darwin":
        raise RuntimeError("T01 requires the macOS sandbox. No unrestricted fallback.")
    parent, child = socket.socketpair()
    with parent, child, tempfile.TemporaryDirectory() as empty:
        process = subprocess.Popen(
            [
                sys.executable,
                "-IB",
                str(Path(__file__).with_name("worker.py").resolve()),
            ],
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
            parent.sendall(struct.pack("!I", len(policy.source)) + policy.source)
            if receive(parent, 1, time.monotonic() + 2) != b"A":
                raise ConnectionError("Policy failed to start")
            yield RemotePolicy(parent)
        finally:
            process.kill()
            process.wait()
