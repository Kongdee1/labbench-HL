"""Summarize all assigned trials. No filtering of rejects or budget failures."""

import csv
import gzip
import json
from math import exp, log, log1p, lgamma, ceil
from pathlib import Path
from statistics import mean, median
from collections import Counter
from evaluate import scene_at, policies, frozen, digest
from plant import GROUPS, FAULTS, trial
from PIL import Image
import io
import base64

HERE = Path(__file__).resolve().parent
ARMS = ("once", "proportional", "adaptive")


def lower(k, n):
    """One-sided exact lower bound, invert P(X >= k) = .01."""
    if not 0 <= k <= n or n < 1:
        raise ValueError("invalid count")
    if not k:
        return 0.0
    if k == n:
        return 0.01 ** (1 / n)
    logcomb = lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)
    a, b = 0.0, k / n
    for _ in range(52):
        p = (a + b) / 2
        prob = exp(logcomb + k * log(p) + (n - k) * log1p(-p))
        tail = prob
        for j in range(k, n):
            prob *= ((n - j) / (j + 1)) * (p / (1 - p))
            tail += prob
            if prob < 1e-18:
                break
        if tail < 0.01:
            a = p
        else:
            b = p
    return a


def summary(subset):
    n = len(subset)
    k = sum(int(r["ok"]) for r in subset)
    err = [int(r["error"]) / 1000 for r in subset]
    duration = [float(r["time"]) for r in subset]
    actions = [
        sum(
            float(x) != 0 for x in r["actions"].split() if x not in ("accept", "reject")
        )
        - int(r["outcome"] in ("budget", "invalid_return", "invalid", "unsettled"))
        for r in subset
    ]

    def p95(numbers):
        return sorted(numbers)[ceil(0.95 * n) - 1]

    return dict(
        n=n,
        ok=k,
        wide=sum(int(r["wide"]) for r in subset),
        rate=k / n,
        lower99=lower(k, n) if n == 5000 else None,
        bias=mean(err),
        mae=mean(map(abs, err)),
        p95=p95(map(abs, err)),
        maximum=max(map(abs, err)),
        avg_time=mean(duration),
        median_time=median(duration),
        p95_time=p95(duration),
        avg_moves=mean(actions),
        avg_waste=mean(int(r["waste"]) for r in subset) / 1000,
        reversals=sum(int(r["waste"]) > 0 for r in subset),
        false_reverse=sum(int(r["false_reverse"]) for r in subset),
        false_accept=sum(int(r["false_accept"]) for r in subset),
        failed=Counter(r["outcome"] for r in subset if r["ok"] == "0"),
    )


def read(file, groups, n, arms):
    root = HERE / "archive"
    meta = json.loads((root / (file + ".json")).read_text())
    if meta["manifest"] != digest(HERE / "manifest.json"):
        raise ValueError(file)
    with gzip.open(root / (file + ".csv.gz"), "rt") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != len(groups) * n * len(arms) or len(rows) != meta["rows"]:
        raise ValueError("incomplete")
    expected = ((g, str(i), arm) for g in groups for i in range(n) for arm in arms)
    for row, key in zip(rows, expected, strict=True):
        if (row["group"], row["index"], row["arm"]) != key:
            raise ValueError("unpaired")
    return rows


def examples(root, rows, chosen):
    demo = []
    arm = policies(frozen())["adaptive"]
    for g, i in chosen:
        s = scene_at(root, g, i)
        frames = []
        result = trial(s, arm, frames)
        original = next(r for r in rows if r["group"] == g and r["index"] == str(i))
        assert all(str(val) == original[key] for key, val in result.items())
        entries = []
        replay = arm(s.target, s.water)
        for pixels, t, act, inside, readings in frames:
            f = io.BytesIO()
            Image.frombytes("RGB", (76, 60), pixels).save(f, format="PNG")
            assert replay(Image.open(f).tobytes()) == act
            entries.append(
                dict(
                    t=round(t, 2),
                    act=act,
                    inside=inside,
                    values=readings,
                    png=base64.b64encode(f.getvalue()).decode(),
                )
            )
        demo.append(
            dict(group=g, index=i, target=s.target, water=s.water, frames=entries)
        )
    return demo


def main():
    root = json.loads((HERE / "manifest.json").read_text())["root"]
    test = read("test", GROUPS, 5000, ARMS)
    stress = read("faults", FAULTS, 200, ("adaptive",))
    arms = {arm: [r for r in test if r["arm"] == arm] for arm in ARMS}
    a = arms["adaptive"]
    p = arms["proportional"]
    metrics = {
        name: {
            g: summary([r for r in data if g == "total" or r["group"] == g])
            for g in (*GROUPS, "total")
        }
        for name, data in arms.items()
    }
    metrics["by_target"] = {
        t: summary([r for r in a if r["target"] == t])
        for t in ("500000", "1000000", "2000000")
    }
    metrics["faults"] = {
        g: summary([r for r in stress if r["group"] == g]) for g in FAULTS
    }
    metrics["paired"] = Counter(x["ok"] + y["ok"] for x, y in zip(a, p, strict=True))
    metrics["paired_by_group"] = {
        g: Counter(
            x["ok"] + y["ok"] for x, y in zip(a, p, strict=True) if x["group"] == g
        )
        for g in GROUPS
    }
    metrics["fault_detail"] = Counter(
        r["outcome"] + ("_high" if int(r["error"]) > 0 else "_low")
        for r in a
        if r["ok"] == "0"
    )
    for name, data in metrics.items():
        if name in ("adaptive", "paired", "fault_detail", "by_target"):
            print(name, data)
    for name in ("once", "proportional"):
        print(name, metrics[name]["total"])
    (HERE / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    chosen = [(g, 0) for g in GROUPS]
    for group, key, value in [
        ("bursts", "outcome", "reject"),
        ("bursts", "outcome", "budget"),
        ("shift", "false_reverse", "1"),
    ]:
        matches = [r for r in a if r["group"] == group and r[key] == value]
        if matches:
            chosen.append((group, int(matches[0]["index"])))
    chosen.extend((g, 0) for g in FAULTS)
    data = examples(root, a + stress, chosen)
    (HERE / "examples.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
