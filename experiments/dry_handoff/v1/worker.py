"""DH1-only transport. Install the original macOS sandbox before loading policy bytes."""

import builtins
import math
import socket
import struct

import numpy as np
from benchmark.worker import restrict
from labbench.api import Action, Sensors


def main():
    ch = socket.socket(fileno=0)
    inp = ch.makefile("rb")
    restrict()
    ch.sendall(b"R")
    (size,) = struct.unpack("!I", inp.read(4))
    scope = dict(Action=Action, Sensors=Sensors, np=np, math=math)
    scope["__builtins__"] = {
        k: v
        for k, v in vars(builtins).items()
        if k not in {"__import__", "open", "exec", "compile", "eval", "input"}
    }
    exec(compile(inp.read(size), "<policy>", "exec"), scope)
    act = scope["act"]
    ch.sendall(b"A")
    statuses = ("move", "done", "occupied", "wrong", "uncertain")
    while header := inp.read(48):
        values = struct.unpack("!6d", header)
        image = None
        if values[0] == 0:
            image = np.frombuffer(inp.read(640 * 360 * 3), dtype=np.uint8).reshape(
                360, 640, 3
            )
        action, wait, status = act(Sensors(values[0], values[1:], (0.0,) * 5, image))
        if type(action) is not Action:
            raise TypeError
        ch.sendall(
            struct.pack(
                "!5dB",
                action.x,
                action.y,
                action.z,
                action.gap,
                wait,
                statuses.index(status),
            )
        )


if __name__ == "__main__":
    main()
