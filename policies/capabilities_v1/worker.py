"""Strictly one JSON observation and one response per line."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from policies.capabilities_v1 import logistics, motion, quantities, records
from policies.capabilities_v1.core import invoke

ACTIONS = {
    name: fn
    for module in (logistics, motion, quantities, records)
    for name, fn in vars(module).items()
    if name[:-2].isupper() and name[-2:].isdigit() and callable(fn)
}

if __name__ == "__main__":
    for line in sys.stdin:
        code, obs, params = json.loads(line)
        output = (
            invoke(ACTIONS[code], obs, params)
            if code in ACTIONS
            else {"error": "unknown"}
        )
        print(json.dumps(output, allow_nan=False), flush=True)
