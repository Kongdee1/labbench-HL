"""Run both versions over the same C2 process and sensor boundary."""

from contextlib import contextmanager, ExitStack
from pathlib import Path
import json
import subprocess
import sys

from policies.capabilities_v1.core import invoke
from ..v1.judges import AUDIT
from ..v2.station import ROOT, wire, channel as baseline

HERE = Path(__file__).resolve().parent
POLICY = ROOT / "policies/capabilities_v3/controller.py"


def checked_receipt(key, obs):
    """Additional record validation only. Never change an original judge or its score."""
    raw = invoke(AUDIT[key], obs, {})
    if "change" not in raw:
        return raw
    if key == "VOL07":
        if any(type(obs[k]) is not bool for k in ("disposed", "violation")):
            return {"stop": "receipt-flag"}
        numbers = [v for k, v in obs.items() if k.endswith("_ul")]
    else:
        numbers = [obs[k] for k in ("start", "end", "reference", "blank")]
        numbers.extend(obs["observations"].values())
        if obs["reference"] <= 0:
            return {"stop": "reference"}
    if not all(type(v) in (int, float) for v in numbers):
        return {"stop": "numeric-field"}
    return raw


@contextmanager
def channel(tuning):
    if tuning is None:
        with baseline("combined") as step:
            yield step
        return
    with ExitStack() as stack:
        workers = {}

        def step(key, obs, factor=1):
            if key in AUDIT:
                return invoke(AUDIT[key], obs, {})
            scope = (
                "scale"
                if key.startswith(("CAL", "MASS"))
                else "volume"
                if key.startswith("VOL") or key == "compensate"
                else "device"
            )
            if scope not in workers:
                proc = stack.enter_context(
                    subprocess.Popen(
                        [sys.executable, "-I", "-B", "-u", str(POLICY)],
                        cwd=POLICY.parent,
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                    )
                )
                stack.callback(proc.stdin.close)
                workers[scope] = proc
            proc = workers[scope]
            params = dict(
                gain=0.55,
                threshold=85,
                compensation=factor,
                spaced=True,
                adapt=True,
                tuning=tuning,
            )
            proc.stdin.write(wire([key, obs, params]) + b"\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        yield step
