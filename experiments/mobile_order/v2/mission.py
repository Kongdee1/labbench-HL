"""Adapt the original isolated MO1 generator to physical motion and RGB observations."""

from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from ...capabilities.v2.station import ROOT, wire
from ...device_handoff.v1.ports import connected
from .plant import Mobile, Stop, guard
from .scene import SITES
from .volume import sample

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "v1"
POLICY = ROOT / "policies/mobile_order/h1.py"
MODES = (
    "normal",
    "wait",
    "restart",
    "shift",
    "displaced",
    "identity",
    "occluded",
    "timeout",
    "missing_tip",
    "full",
)


@contextmanager
def dispatch():
    code = POLICY.read_bytes()
    frozen = json.loads((OLD / "freeze.json").read_bytes())
    guard(
        frozen["files"][str(POLICY.relative_to(ROOT))]["sha256"]
        == sha256(code).hexdigest(),
        "MO1",
    )
    with subprocess.Popen(
        [sys.executable, "-I", "-u", str(OLD / "worker.py")],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as proc:

        def command(msg):
            proc.stdin.write(wire(msg) + b"\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        proc.stdin.write(wire(code.decode()) + b"\n")
        try:
            yield command
        finally:
            proc.stdin.close()


class Mission(Mobile):
    def __init__(self, seed, mode, step, record=False):
        if mode not in MODES:
            raise ValueError(mode)
        super().__init__(seed, mode, record)
        self.step = step
        self.starts = []
        self.saved = {}
        self.posted = []
        self.receipts = {}
        self.released = False
        self.verified = False
        self.seen = False
        self.free = False
        self.failed = ""
        self.closed = False
        self.job = dict(
            source="S101",
            item=self.item,
            ports={"inspect": ["W202"], "read": ["D303"]},
            needs={"inspect": [], "read": ["inspect"]},
            xy={name: [x, 0] for name, x in SITES.items()},
        )

    def dispense(self, i):
        return sample(
            self.step,
            self.seed + 10 + i,
            (200, 350)[i],
            i + 1,
            ("air", "direct")[i],
            self.item,
        )

    def begin(self, service):
        guard(
            self.locked
            and self.holder == self.site
            and self.site in self.job["ports"][service],
            "device_seat",
        )
        key = self.item + "/" + service
        guard(key not in self.starts, "duplicate_action")
        self.key = key
        self.polls = self.permits = 0
        self.released = False
        if service == "inspect":
            self.tools(self.dispense)
            self.starts.append(key)
            self.receipts[key] = sha256(wire(self.volumes)).hexdigest()
        else:
            guard(
                len(self.volumes) == 2 and self.item + "/inspect" in self.saved,
                "dependency",
            )
            v = self.volumes[-1]
            self.port.call(
                "fixture",
                key,
                volume=v["target"] + v["error_ul"],
                mass=0,
                field=[1.0] * 8,
                noise=self.seed,
                fault="timeout" if self.mode == "timeout" else "",
            )
            self.request = dict(
                order=self.item, action=key, item=self.item, device="D01"
            )
            self.starts.append(key)
            self.ack = self.port.call("start", key, request=self.request)
            if self.mode in ("restart", "displaced"):
                self.port.proc.kill()
                self.connection.__exit__(None, None, None)
                self.ack = None
                self.verified = self.seen = False
                self.log("restart", key=key)
                if self.mode == "displaced":
                    self.move(drift=0.008)
                self.connect()
                return None
        return key

    def poll(self, key):
        guard(key == self.key and self.holder == self.site, "wrong_run")
        self.polls += 1
        self.advance(50)
        if key.endswith("/read"):
            if self.ack is None:
                guard(self.verified and self.seen and self.locked, "no_rescan")
                self.ack = self.port.call("lookup", key)
                self.log("reconcile", key=key)
            guard(self.ack and self.ack["request"] == self.request, "unknown_run")
            if self.polls < (5 if self.mode == "wait" else 2):
                return None
            run = self.ack["run"]
            reply = self.port.call("complete", key, run=run)
            data = json.loads(reply["raw"])
            guard(
                reply["run"] == data["run"] == run
                and data["item"] == self.item
                and reply["action"] == data["action"] == key
                and reply["state"] == "done"
                and reply["stopped"][-1]
                and reply["access"][-1],
                "receipt",
            )
            self.receipts[key] = sha256(reply["raw"].encode()).hexdigest()
        return key

    def permit(self):
        guard(self.key in self.saved, "missing_result")
        self.permits += 1
        self.advance(50)
        ok = True
        if self.key.endswith("/read"):
            p = self.port.call(
                "permit", self.key, run=self.ack["run"], clock=self.permits
            )
            guard(p["run"] == self.ack["run"] and p["item"] == self.item, "permission")
            ok = p["clear"] and p["granted"]
        self.released = ok
        if not ok:
            self.failed = "timeout"
        return ok

    def event(self, code, arg=None):
        if code == "ERR01":
            raise Stop(self.failed or "policy")
        if code.startswith("PLAN"):
            return True
        if code.startswith("NAV"):
            if code == "NAV01":
                self.verified = self.seen = self.free = False
            return self.nav(code, arg)
        if code.startswith("ID"):
            result = self.identify(code)
            if code == "ID01":
                self.verified = result == self.site
                if not self.verified:
                    self.failed = "localization"
                    self.locked = False
            if code == "ID02":
                self.seen = result == self.item
                self.failed = "unreadable" if result is None else "identity"
            if code == "ID03":
                self.free = result
                if not result:
                    self.failed = "occupied"
            return result
        if code.startswith("PICK"):
            guard(self.verified and self.seen and self.free, "identity_guard")
            if self.holder not in ("nest", "S101"):
                guard(self.released, "not_released")
            res = self.pick(code)
            if code == "PICK06":
                self.seen = self.free = False
                self.released = False
            return res
        if code == "DEV01":
            return self.begin(arg)
        if code == "DEV02":
            return self.poll(arg)
        if code == "DEV03":
            return self.permit()
        if code == "LOG02":
            guard(arg == self.key and arg in self.receipts, "result")
            self.saved[arg] = self.receipts[arg]
        elif code == "LOG01":
            guard(self.holder == "S101" and self.touches("sample", "padS101"), "return")
        elif code == "LOG03":
            guard(self.saved.get(arg) == self.receipts[arg], "post")
            self.posted.append(arg)
        elif code == "LOG04":
            guard(
                self.holder == "S101"
                and self.posted == self.starts
                and len(self.posted) == 2,
                "close",
            )
            self.closed = True
        else:
            raise Stop("unknown")
        return True

    def connect(self):
        self.connection = connected(self.folder)
        self.port = self.connection.__enter__()

    def execute(self, command):
        reason = ""
        with TemporaryDirectory() as self.folder:
            self.connect()
            try:
                msg = {"job": self.job}
                for _ in range(200):
                    action = command(msg)
                    guard(isinstance(action, list), "worker_error")
                    self.log("command", code=action[0])
                    reply = self.event(*action)
                    self.trace.append(
                        dict(
                            t=round(self.d.time, 3),
                            event="reply",
                            code=action[0],
                            value=reply,
                        )
                    )
                    if self.closed:
                        break
                    msg = {"reply": reply}
                else:
                    raise Stop("budget")
            except Stop as e:
                reason = str(e)
                self.log("hold", reason=reason)
            finally:
                self.connection.__exit__(None, None, None)
        return dict(
            seed=self.seed,
            mode=self.mode,
            reason=reason,
            closed=self.closed,
            holder=self.holder,
            item=self.item,
            seconds=round(self.d.time, 3),
            moves=self.moves,
            volumes=self.volumes,
            starts=self.starts,
            saved=self.saved,
            posted=self.posted,
            trace=self.trace,
            images=self.snaps,
            holes=self.holes,
            bin=self.bin,
            min_N=self.min_force if self.min_force < 1e6 else None,
        )
