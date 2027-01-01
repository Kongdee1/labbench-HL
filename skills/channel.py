"""能力通道：技能只能经由这里调用已冻结的能力程序和独立判分程序。

分工：
- `actions` 是 97 项能力表里的执行编号，实现已冻结，本层只调用，不改写。
- `judges` 是独立判分程序。它说不行，就是 uncertain，不是 failed：结果不可信，
  而不是动作失败。两者永远不能互相替代。
"""

import hashlib
from pathlib import Path

from policies.capabilities_v1.core import invoke
from policies.capabilities_v1.worker import ACTIONS
from experiments.capabilities.v1.judges import AUDIT

from .contract import Failed, Uncertain

ROOT = Path(__file__).resolve().parents[1]
FROZEN = (
    "policies/capabilities_v1/core.py",
    "policies/capabilities_v1/logistics.py",
    "policies/capabilities_v1/motion.py",
    "policies/capabilities_v1/quantities.py",
    "policies/capabilities_v1/records.py",
    "experiments/capabilities/v1/judges.py",
)


def digests():
    """被调用程序的指纹。入账时一并保存，便于日后复核用的是哪一版。"""
    out = {}
    for name in FROZEN:
        path = ROOT / name
        if path.exists():
            out[name] = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    return out


class Channel:
    def __init__(self, actions=None, judges=None):
        self.actions = dict(ACTIONS if actions is None else actions)
        self.judges = dict(AUDIT if judges is None else judges)
        self.log = []
        self._mark = 0

    def step(self, key, obs, params=None, judge=False):
        table = self.judges if judge else self.actions
        if key not in table:
            raise Failed(f"{key}:unknown-action")
        out = invoke(table[key], obs, params or {})
        self.log.append(
            {"action": key, "judge": judge, "fields": sorted(obs), "out": out}
        )
        if "stop" in out:
            reason = f"{key}:{out['stop']}"
            raise Uncertain(reason) if judge else Failed(reason)
        if "error" in out:
            raise Failed(f"{key}:{out['error']}")
        return out

    def value(self, key, obs, params=None, judge=False):
        return self.step(key, obs, params, judge)["value"]

    def taken(self):
        """取走上一次之后记下的步骤，让每个 Result 只带自己的那一段。"""
        steps = self.log[self._mark :]
        self._mark = len(self.log)
        return steps
