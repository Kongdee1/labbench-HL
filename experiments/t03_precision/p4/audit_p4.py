"""Check ordered, paired archives, then summarize every assigned trial."""

import base64
import csv
import gzip
import hashlib
import io
import json
from collections import Counter
from math import ceil
from statistics import mean
from PIL import Image
from run_p4 import (
    HERE,
    ARMS,
    TEST,
    FAULTS,
    CHECKS,
    check,
    execute,
    scenario,
    sha,
    frozen,
    Dual,
    chosen,
)
from analyze import summary, lower
import verify
from adaptive import Adaptive, primary
from panel import read
from metrology import window, measure


def load(name, groups):
    dev = name == "development"
    path = (HERE if dev else HERE / "archive") / name
    info = json.loads(path.with_suffix(".json").read_text())
    data = gzip.decompress(path.with_suffix(".csv.gz").read_bytes())
    assert hashlib.sha256(data).hexdigest() == info["sha256"]
    if not dev:
        assert info["manifest"] == sha(HERE / "manifest.json")
        replay = json.loads((HERE / "replay" / (name + ".json")).read_text())
        assert all(info[k] == replay[k] for k in ("rows", "manifest", "sha256"))
    rows = list(csv.DictReader(io.StringIO(data.decode())))
    assert len(rows) == info["rows"] == sum(groups.values()) * len(ARMS)
    assignments = (
        (g, str(i), a) for g, n in groups.items() for i in range(n) for a in ARMS
    )
    for r, key in zip(rows, assignments, strict=True):
        assert (r["group"], r["index"], r["arm"]) == key
    for j in range(0, len(rows), 3):
        assert len({(r["target"], r["water"]) for r in rows[j : j + 3]}) == 1
    return {a: rows[i :: len(ARMS)] for i, a in enumerate(ARMS)}


def errors(values):
    values = sorted(abs(x) for x in values)
    return dict(
        n=len(values),
        mae=mean(values),
        p95=values[ceil(0.95 * len(values)) - 1],
        maximum=max(values),
    )


def details(rows):
    x = summary(rows)
    x["veto"] = Counter(r["veto"] for r in rows if r["veto"])
    x["exposed"] = sum(int(r["active"]) for r in rows)
    x["false_upper99"] = (
        1 - lower(len(rows), len(rows)) if x["false_accept"] == 0 else None
    )
    x["diagnoses"] = Counter(r["flags"] or "within" for r in rows if r["ok"] == "0")
    x["no_moves"] = sum(int(r["moves"]) == 0 for r in rows)
    x["fitted"] = sum(int(r["fits"]) > 0 for r in rows)
    x["repeat_trials"] = sum(int(r["extra"]) > 0 for r in rows)
    x["extra_reads"] = sum(int(r["extra"]) for r in rows)
    x["within_rejected"] = sum(
        r["outcome"] == "reject" and not r["flags"] for r in rows
    )
    x["conflict_upper99"] = 1 - lower(len(rows) - x["veto"]["conflict"], len(rows))
    optical = [
        (int(r["optical"]) - int(r["target"]) - int(r["error"])) / 1000
        for r in rows
        if r["optical"]
    ]
    if optical:
        x["camera_mg"] = errors(optical)
    return x


def summarize(data, groups):
    result = {}
    for g in groups:
        split = {a: [r for r in data[a] if r["group"] == g] for a in ARMS}
        result[g] = {a: details(split[a]) for a in ARMS}
        result[g]["paired"] = Counter(
            x["ok"] + y["ok"] for x, y in zip(split["p3"], split["p4"], strict=True)
        )
        result[g]["rescued"] = sum(
            a["veto"] == "conflict" and b["ok"] == "1"
            for a, b in zip(split["p3"], split["p4"], strict=True)
        )
        result[g]["changed"] = sum(
            a["actions"] != b["actions"]
            for a, b in zip(split["p3"], split["p4"], strict=True)
        )
    return result


def png(mode, size, raw):
    buf = io.BytesIO()
    Image.frombytes(mode, size, raw).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def trace(root, reserve, row, title):
    latest = row["arm"] == "p41"
    get = verify.scenario if latest else scenario
    run = verify.execute if latest else execute
    g, i = row["group"], int(row["index"])
    s = get(root, g, i)
    frames = []
    out = run(s, g, row["arm"], reserve, chosen(), frames)
    assert all(("" if val is None else str(val)) == row[k] for k, val in out.items())
    guard = (Adaptive if latest else Dual)(s.target, s.water, reserve, chosen())
    steps = []
    for panel, side, strip, a, b, action, truth, opt, gap, t in frames:
        band = window(side, s.water)
        assert guard.step(panel, band, strip, a, b) == action
        assert guard.optical == opt and guard.gap == gap
        simple = measure(strip, band, guard.rho)
        steps.append(
            dict(
                panel=png("RGB", (76, 60), panel),
                side=png("RGB", (96, 240), side),
                strip=png("L", (896, 224), strip) if strip else None,
                act=action,
                ref=png("RGB", (76, 60), a),
                a=guard.a,
                b=guard.b,
                raw=simple,
                fits=guard.fits,
                extra=guard.extra,
                truth=truth,
                opt=opt,
                gap=gap,
                time=round(t, 2),
                meter=read(panel),
                primary=primary(panel),
            )
        )
    return dict(
        title=title,
        arm=row["arm"],
        group=g,
        index=i,
        target=s.target,
        water=s.water,
        ref_b=png("RGB", (76, 60), b),
        frames=steps,
        outcome=out["outcome"],
        veto=out["veto"],
        false_accept=out["false_accept"],
    )


def generate():
    plan = check()
    test = load("test", TEST)
    faults = load("faults", FAULTS)
    dev = load("development", CHECKS)
    stats = dict(
        test=summarize(test, TEST),
        faults=summarize(faults, FAULTS),
        development=summarize(dev, CHECKS),
        total={a: details(test[a]) for a in ARMS},
    )
    (HERE / "metrics.json").write_text(json.dumps(stats, indent=2) + "\n")
    examples = []

    def pick(g, title, predicate=lambda old, r: True):
        dataset = test if g in TEST else faults
        pair = zip(dataset["p3"], dataset["p4"], strict=True)
        r = next((r for old, r in pair if r["group"] == g and predicate(old, r)), None)
        if r:
            examples.append(trace(plan["root"], reserve, r, title))

    reserve = frozen()["reserve"]
    pick("online", "出料后双重偏差")
    pick("combined", "开工前发现标定偏高", lambda old, r: old["false_accept"] == "1")
    pick(
        "correlated_beads",
        "相关颗粒恢复交付",
        lambda old, r: old["veto"] == "conflict" and r["ok"] == "1",
    )
    pick("correlated_beads", "相关料面复拍", lambda old, r: int(r["extra"]) > 0)
    for g, label in [
        ("corr5", "相关颗粒 +5 mg"),
        ("corr10", "相关颗粒 +10 mg"),
        ("bad_b", "标准 B 偏高"),
        ("static", "重复拍摄固定表面"),
        ("late5", "水样 +5 mg"),
        ("late10", "水样 +10 mg"),
        ("water", "常规水样"),
        ("slow", "慢响应水样"),
        ("beads", "自由颗粒"),
        ("bursts", "间歇出料"),
        ("shift", "流量突变"),
    ]:
        pick(g, label)
    pick("common", "双标准同偏漏检", lambda old, r: r["false_accept"] == "1")
    pick("skew", "不对称表面拒绝", lambda old, r: r["outcome"] == "reject")
    pick("late2", "小偏差漏检", lambda old, r: r["false_accept"] == "1")
    for reason, label in [("budget", "给料次数耗尽"), ("reject", "原控制器拒绝")]:
        pick("bursts", label, lambda old, r: r["outcome"] == reason and not r["veto"])
    pick("shift", "主秤越界误放行", lambda old, r: r["false_accept"] == "1")
    (HERE / "examples.json").write_text(
        json.dumps(examples, separators=(",", ":"), ensure_ascii=False) + "\n"
    )


def confirmation_rows(name):
    groups, arms = verify.PHASES[name]
    path = HERE / "validation" / name
    meta = json.loads(path.with_suffix(".json").read_text())
    replica = json.loads((HERE / "replay" / ("verify-" + name + ".json")).read_text())
    assert meta["manifest"] == sha(verify.PLAN)
    assert all(meta[k] == replica[k] for k in ("manifest", "sha256", "rows"))
    raw = gzip.decompress(path.with_suffix(".csv.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == meta["sha256"]
    data = list(csv.DictReader(io.StringIO(raw.decode())))
    assert len(data) == meta["rows"] == sum(groups.values()) * len(arms)
    expected = (
        (g, str(i), a) for g, n in groups.items() for i in range(n) for a in arms
    )
    for row, key in zip(data, expected, strict=True):
        assert (row["group"], row["index"], row["arm"]) == key
    return data


def confirmation():
    plan = verify.check()
    report = {}
    examples = []
    for name, (groups, arms) in verify.PHASES.items():
        rows = confirmation_rows(name)
        if name == "test":
            report["total"] = details(rows)
        report[name] = {}
        for g in groups:
            cases = [r for r in rows if r["group"] == g]
            report[name][g] = {
                a: details(cases[i :: len(arms)]) for i, a in enumerate(arms)
            }
            labels = {
                "online": "在线双重偏差",
                "combined": "首次给料前拦截",
                "correlated_beads": "相关颗粒正常交付",
                "corr5": "相关颗粒 +5 mg",
                "corr10": "相关颗粒 +10 mg",
                "bad_b": "标准 B 偏高",
                "static": "固定料面",
                "late5": "水样 +5 mg",
                "late10": "水样 +10 mg",
                "water": "常规水样",
                "slow": "慢响应水样",
                "beads": "自由颗粒",
                "bursts": "间歇颗粒",
                "shift": "流量突变",
                "common": "两标准同时偏高",
                "late2": "小偏差漏检",
                "uniform_0": "不规则均匀纹理",
                "gaussian_0": "不规则高斯纹理",
                "skewed_0": "不规则偏斜纹理",
            }

            def pick(label, predicate):
                row = next(
                    (r for r in cases if r["arm"] == "p41" and predicate(r)), None
                )
                if row:
                    examples.append(
                        trace(plan["root"], frozen()["reserve"], row, label)
                    )

            if g in labels:
                pick(
                    labels[g],
                    lambda r: r["false_accept"] == "1"
                    if g in ("common", "late2")
                    else True,
                )
            if g == "correlated_beads":
                pick("料面复拍", lambda r: int(r["extra"]) > 0)
                pick("相关颗粒视觉误拒", lambda r: r["veto"] == "conflict")
            if g == "bursts":
                pick("用尽给料次数", lambda r: r["outcome"] == "budget")
            if g == "shift":
                pick("单独核对主秤", lambda r: r["veto"] == "primary")
    examples.sort(
        key=lambda r: {"online": 0, "combined": 1, "correlated_beads": 2}.get(
            r["group"], 3
        )
    )
    (HERE / "validation-metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    (HERE / "validation-examples.json").write_text(
        json.dumps(examples, separators=(",", ":"), ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    generate()
    confirmation()
