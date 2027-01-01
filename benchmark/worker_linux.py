"""Trusted child bootstrap for Linux. Install OS restrictions before any source.

`worker.py` is pinned by sha256 in frozen validation records, so the Linux path
lives here instead of branching inside it. The wire protocol is identical; only
the order differs, because the namespace step has to happen before a numerical
library starts the thread pool that would make the kernel refuse it.
"""

import math
import socket
import struct
import sys
from pathlib import Path

# Run from an empty directory with -I, so the checkout is not on the path yet.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmark.sandbox_linux import enter_namespaces, restrict_linux

enter_namespaces()

import numpy as np

from labbench.api import Action, Sensors


def main():
    channel = socket.socket(fileno=0)
    stream = channel.makefile("rb")
    restrict_linux()
    channel.sendall(b"R")
    (size,) = struct.unpack("!I", stream.read(4))
    scope = dict(Action=Action, Sensors=Sensors, np=np, math=math)
    exec(compile(stream.read(size), "<policy>", "exec"), scope)
    act = scope["act"]
    channel.sendall(b"A")
    while header := stream.read(88):
        values = struct.unpack("!11d", header)
        rgb = np.frombuffer(stream.read(480 * 640 * 3), dtype=np.uint8).reshape(
            480, 640, 3
        )
        action = act(Sensors(values[0], values[1:6], values[6:], rgb))
        if type(action) is not Action:
            raise TypeError("Expected Action")
        channel.sendall(struct.pack("!4d", action.x, action.y, action.z, action.gap))


if __name__ == "__main__":
    main()
