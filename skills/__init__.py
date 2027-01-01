"""共享技能库：小脑这一侧的统一入口。

对大脑只暴露两件事：`catalog()` 看有哪些技能，`run_order()` 提交一张工单的计划。
技能内部调用的是已冻结的能力程序，本包不改写它们。
"""

from .contract import DONE, FAILED, REFUSED, RESULTS, UNCERTAIN, Param, Result, Skill
from .channel import Channel, digests
from .order import Order
from .bench import Bench
from .qpcr import SKILLS, catalog
from .orchestrator import Run, check_plan, default_plan, run_order

__all__ = [
    "DONE",
    "REFUSED",
    "FAILED",
    "UNCERTAIN",
    "RESULTS",
    "Param",
    "Result",
    "Skill",
    "Channel",
    "digests",
    "Order",
    "Bench",
    "SKILLS",
    "catalog",
    "Run",
    "check_plan",
    "default_plan",
    "run_order",
]
