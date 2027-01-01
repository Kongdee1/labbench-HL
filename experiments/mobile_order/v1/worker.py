"""Reviewed local policies only. No simulator imports or case metadata."""

import json
import sys

scope = {"__name__": "policy"}
exec(compile(json.loads(sys.stdin.readline()), "<policy>", "exec"), scope)
for line in sys.stdin:
    msg = json.loads(line)
    try:
        if "job" in msg:
            agent = scope["run"](msg["job"])
            cmd = next(agent)
        else:
            cmd = agent.send(msg["reply"])
        print(json.dumps(cmd, allow_nan=False), flush=True)
    except Exception as error:
        print(json.dumps({"error": type(error).__name__}), flush=True)
