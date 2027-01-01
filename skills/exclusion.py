"""放行前提：样品里没有滴定曲线看不见的极弱酸，凭据必须由机器核对。

一条水相曲线给不出 pKa 大于约 10.5 的酸的可靠上限。所以工单只引用记录编号，
程序从工位的记录库取出原件，逐项核对。自由文字不算凭据。
核对的是记录存在、未被改动、属于这份样品、方法看得见这类酸、上限够低；
记录本身测得对不对，这里查不出。
"""
import hashlib
import json

from .contract import Refused

COVER_FROM_PKA = 10.5  # 从这里往上由记录负责，往下由曲线负责
SHARE_LIMIT = 0.002  # 记录给出的上限，占样品总酸的份额
# 看得见这类酸的方法。水相滴定不在内：它与本工单有同一个盲区。
ASSAYS = ("nonaqueous-titration", "ion-chromatography")
RECIPE = "batch-record"


def digest(record):
    """记录内容的指纹。工单按“编号@指纹”引用，记录事后改动就对不上。"""
    return hashlib.sha256(json.dumps(record, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def reference(record):
    return f"{record['id']}@{digest(record)}"


def _number(value, low, high):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high


def check_exclusion(sample, ref, lookup, today):
    """通过则返回弱酸份额上限，否则在任何动作之前拒单。"""
    refuse = lambda why: Refused(f"evidence:{sample}:{why}")
    if not isinstance(ref, str) or ref.count("@") != 1:
        raise refuse("missing")
    record = lookup(ref.split("@")[0])
    if not isinstance(record, dict):
        raise refuse("not-found")
    if reference(record) != ref:
        raise refuse("altered")
    if record.get("sample") != sample:
        raise refuse("other-sample")
    if not _number(record.get("valid_until"), today, float("inf")):
        raise refuse("expired")
    method = record.get("method")
    if method == RECIPE:
        parts = record.get("acids")
        if record.get("complete") is not True or not parts or not all(
                _number(a.get("pka"), -20, 60) and _number(a.get("share"), 0, 1) for a in parts):
            raise refuse("incomplete")
        if abs(sum(a["share"] for a in parts) - 1) > 1e-3:
            raise refuse("incomplete")
        bound = sum(a["share"] for a in parts if a["pka"] >= COVER_FROM_PKA)
    elif method in ASSAYS:
        if not _number(record.get("from_pka"), -20, COVER_FROM_PKA) or not _number(record.get("upper_share"), 0, 1):
            raise refuse("does-not-cover")
        bound = record["upper_share"]
    else:
        raise refuse("method-cannot-see-it")
    if bound > SHARE_LIMIT:
        raise refuse("weak-acid-present")
    return bound
