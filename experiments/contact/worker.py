"""Receive only reviewed source, public cue and observations, never scenario IDs."""

import socket
import struct
import math
import numpy as np
from benchmark.worker import restrict
from labbench.api import Action, Sensors


def main():
    sock = socket.socket(fileno=0)
    reader = sock.makefile("rb")
    restrict()
    sock.sendall(b"R")
    (size,) = struct.unpack("!I", reader.read(4))
    code = compile(reader.read(size), "<contact-policy>", "exec")
    while cue := reader.read(16):
        scope = dict(np=np, math=math, Action=Action)
        exec(code, scope)
        controller = scope["run"](struct.unpack("!2d", cue))
        packet = None
        while True:
            try:
                action = controller.send(packet)
            except StopIteration:
                sock.sendall(b"E")
                break
            if action == "rgb":
                sock.sendall(b"P")
                packet = (
                    None
                    if reader.read(1) == b"N"
                    else np.frombuffer(reader.read(480 * 640 * 3), np.uint8).reshape(
                        480, 640, 3
                    )
                )
            else:
                if type(action) is not Action:
                    raise TypeError("Expected Action")
                sock.sendall(
                    b"M" + struct.pack("!4d", action.x, action.y, action.z, action.gap)
                )
                if reader.read(1) == b"E":
                    break
                v = struct.unpack("!11d", reader.read(88))
                packet = Sensors(v[0], v[1:6], v[6:], None)


if __name__ == "__main__":
    main()
