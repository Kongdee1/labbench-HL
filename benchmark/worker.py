"""Trusted child bootstrap. Install OS restrictions before receiving any source."""

import ctypes
import math
import os
import resource
import socket
import struct

import numpy as np

from labbench.api import Action, Sensors


def restrict():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    error = ctypes.c_char_p()
    sandbox = ctypes.CDLL("/usr/lib/libsandbox.dylib")
    if sandbox.sandbox_init(b"(version 1)(deny default)", 0, ctypes.byref(error)):
        raise RuntimeError("Sandbox setup failed")
    # Check actual denial before signalling readiness.
    try:
        os.open(__file__, os.O_RDONLY)
    except PermissionError:
        return
    raise RuntimeError("Sandbox failed to deny reads")


def main():
    channel = socket.socket(fileno=0)
    stream = channel.makefile("rb")
    restrict()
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
