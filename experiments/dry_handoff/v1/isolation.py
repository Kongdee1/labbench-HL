"""Independent, fail-closed policy process per direction. No reference or scenario inputs."""

import socket
import struct
import sys
import tempfile
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from benchmark.isolation import FrozenPolicy, receive


@contextmanager
def isolated(path, sha256):
    if sys.platform != "darwin":
        raise RuntimeError("Requires the macOS sandbox")
    source = FrozenPolicy.load(path, sha256).source
    parent, child = socket.socketpair()
    with parent, child, tempfile.TemporaryDirectory() as tmp:
        proc = subprocess.Popen(
            [
                sys.executable,
                "-IB",
                str(Path(__file__).with_name("worker.py").resolve()),
            ],
            stdin=child,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={},
            cwd=tmp,
            close_fds=True,
        )
        child.close()
        try:
            if receive(parent, 1, time.monotonic() + 10) != b"R":
                raise RuntimeError("Sandbox failed")
            parent.settimeout(2)
            parent.sendall(struct.pack("!I", len(source)) + source)
            if receive(parent, 1, time.monotonic() + 2) != b"A":
                raise RuntimeError("Policy load failed")

            def query(t, joints, rgb):
                deadline = time.monotonic() + 1
                parent.settimeout(1)
                parent.sendall(struct.pack("!6d", t, *joints))
                if t == 0:
                    if rgb.shape != (360, 640, 3) or rgb.dtype != np.uint8:
                        raise ValueError("RGB frame required")
                    parent.sendall(memoryview(rgb).cast("B"))
                reply = struct.unpack("!5dB", receive(parent, 41, deadline))
                if not np.isfinite(reply).all() or reply[5] >= 5:
                    raise ValueError("invalid reply")
                return (
                    np.array(reply[:4]),
                    reply[4],
                    ("move", "done", "occupied", "wrong", "uncertain")[reply[5]],
                )

            yield query
        finally:
            proc.kill()
            proc.wait()
