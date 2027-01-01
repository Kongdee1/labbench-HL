"""统一技能契约：一个入口、四种结果、证据必须齐全。

技能是小脑交给大脑的单位：有名字、有参数、可核验。大脑只负责挑技能、填参数；
编排器核对契约；真正的动作由已冻结的能力程序完成，本模块不碰它们。
"""

from dataclasses import dataclass, field

DONE = "done"
REFUSED = "refused"
FAILED = "failed"
UNCERTAIN = "uncertain"
RESULTS = (DONE, REFUSED, FAILED, UNCERTAIN)


class Refused(Exception):
    """参数或前置条件不通过。什么都没有动。"""


class Failed(Exception):
    """能力程序按自己的规则停下。动作已经开始，但安全地中止了。"""


class Uncertain(Exception):
    """证据缺失或互相矛盾。结果不可信，不得入账。"""


@dataclass(frozen=True)
class Param:
    """一个参数的类型、单位和取值范围。大脑看到的就是这张表。"""

    name: str
    kind: type
    unit: str = ""
    minimum: float = None
    maximum: float = None
    choices: tuple = ()
    required: bool = True

    def check(self, value):
        numeric = self.kind in (int, float)
        if isinstance(value, bool) is not (self.kind is bool):
            raise Refused(f"{self.name}:type")
        if numeric:
            if not isinstance(value, (int, float)):
                raise Refused(f"{self.name}:type")
        elif not isinstance(value, self.kind):
            raise Refused(f"{self.name}:type")
        if self.minimum is not None and value < self.minimum:
            raise Refused(f"{self.name}:below-minimum")
        if self.maximum is not None and value > self.maximum:
            raise Refused(f"{self.name}:above-maximum")
        if self.choices and value not in self.choices:
            raise Refused(f"{self.name}:choice")
        return value

    def describe(self):
        out = {"name": self.name, "type": self.kind.__name__, "required": self.required}
        for key, value in (
            ("unit", self.unit),
            ("minimum", self.minimum),
            ("maximum", self.maximum),
            ("choices", list(self.choices) or None),
        ):
            if value not in (None, "", []):
                out[key] = value
        return out


@dataclass
class Result:
    """技能的唯一返回形态。status 只有四种，reason 说明为什么不是 done。"""

    skill: str
    status: str
    value: object = None
    reason: str = ""
    params: dict = field(default_factory=dict)
    evidence: dict = field(default_factory=dict)
    steps: list = field(default_factory=list)

    @property
    def ok(self):
        return self.status == DONE

    def as_dict(self):
        return {
            "skill": self.skill,
            "status": self.status,
            "value": self.value,
            "reason": self.reason,
            "params": self.params,
            "evidence": sorted(self.evidence),
            "actions": [step["action"] for step in self.steps],
        }


@dataclass(frozen=True)
class Skill:
    """技能的全部对外约定。run 只拿到 bench、channel 和已校验的参数。"""

    name: str
    summary: str
    params: tuple
    requires: tuple
    ensures: tuple
    evidence: tuple
    actions: tuple
    run: object
    limits: dict = field(default_factory=dict)
    gaps: tuple = ()

    def describe(self):
        """给大脑看的技能说明。不含任何执行细节。"""
        return {
            "name": self.name,
            "summary": self.summary,
            "params": [p.describe() for p in self.params],
            "requires": list(self.requires),
            "limits": dict(self.limits),
            "ensures": list(self.ensures),
            "evidence": list(self.evidence),
            "actions": list(self.actions),
            "gaps": list(self.gaps),
            "results": list(RESULTS),
        }

    def bind(self, given):
        """校验参数：多一个、少一个、类型错、超界，都是 refused。"""
        names = {p.name for p in self.params}
        unknown = sorted(set(given) - names)
        if unknown:
            raise Refused(f"unknown-param:{unknown[0]}")
        bound = {}
        for p in self.params:
            if p.name not in given:
                if p.required:
                    raise Refused(f"missing-param:{p.name}")
                continue
            bound[p.name] = p.check(given[p.name])
        return bound

    def __call__(self, bench, channel, **given):
        params = {}
        try:
            params = self.bind(given)
            for name in self.requires:
                if not bench.precondition(name, params):
                    raise Refused(f"requires:{name}")
            value, evidence = self.run(bench, channel, params)
            missing = [k for k in self.evidence if k not in evidence]
            if missing:
                raise Uncertain(f"evidence:{missing[0]}")
            return Result(
                self.name, DONE, value, "", params, evidence, channel.taken()
            )
        except Refused as e:
            return Result(self.name, REFUSED, None, str(e), params, {}, channel.taken())
        except Failed as e:
            return Result(self.name, FAILED, None, str(e), params, {}, channel.taken())
        except Uncertain as e:
            return Result(
                self.name, UNCERTAIN, None, str(e), params, {}, channel.taken()
            )
