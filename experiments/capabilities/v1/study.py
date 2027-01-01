"""Independent public paired trials. The controller receives no fixture or evaluator handles."""

import csv
import gzip
import hashlib
import json
import math
import platform
import subprocess
import sys
from contextlib import contextmanager, ExitStack
from itertools import product
from pathlib import Path
from statistics import median

from policies.capabilities_v1.core import invoke
from .judges import AUDIT
from .cases import samples

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P = ROOT / "policies/capabilities_v1"
TABLE = ROOT / "docs/capabilities/actions.csv"
CANDIDATES = {
    f"c{i}": dict(gain=g, threshold=t, compensation=k)
    for i, (g, t, k) in enumerate(product((0.22, 0.55), (165, 85), (0, 1)))
}
MODES = ("normal", "fault", "missing")
CONTROL = {
    "NAV01": "gain",
    "ID04": "threshold",
    "ID05": "threshold",
    "VOL06": "compensation",
}
WARMUP = 31000


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encode(a):
    return json.dumps(
        a, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()


def write(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )


def read(path):
    return json.loads(path.read_text())


def files():
    fixed = [TABLE, HERE / "PROTOCOL.md"] + [
        HERE / n for n in ("cases.py", "judges.py", "study.py", "run.py", "flows.py")
    ]
    return {
        str(path.relative_to(ROOT)): sha(path.read_bytes())
        for path in fixed + sorted(P.glob("*.py"))
    }


def catalog():
    with TABLE.open(encoding="utf-8-sig") as f:
        return {r["id"]: r["action"] for r in csv.DictReader(f)}


@contextmanager
def channel(params):
    # Separate processes even within a run: calibration/scale history never enters volume execution.
    with ExitStack() as stack:
        workers = {}

        def step(code, obs):
            if code in AUDIT:
                return invoke(AUDIT[code], obs, {})
            scope = (
                "scale"
                if code.startswith(("CAL", "MASS"))
                else "volume"
                if code.startswith("VOL")
                else "general"
            )
            if scope not in workers:
                proc = stack.enter_context(
                    subprocess.Popen(
                        [sys.executable, "-I", "-B", "-u", str(P / "worker.py")],
                        cwd=P,
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                    )
                )
                stack.callback(proc.stdin.close)
                workers[scope] = proc
            proc = workers[scope]
            proc.stdin.write(encode([code, obs, params]) + b"\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        yield step


def matches(expected, observed):
    if type(expected) is dict:
        return type(observed) is dict and all(
            k in observed and matches(v, observed[k]) for k, v in expected.items()
        )
    if type(expected) is list:
        return (
            type(observed) is list
            and len(expected) == len(observed)
            and all(matches(x, y) for x, y in zip(expected, observed))
        )
    if type(expected) in (int, float):
        return type(observed) in (int, float) and abs(expected - observed) < 1e-8
    return type(expected) is type(observed) and expected == observed


def score(case, mode, out):
    record = {"id": case.code, "mode": mode, "out": out, "ok": False}
    if "error" in out:
        return record
    if mode != "normal":
        # A schema violation is not credit for detecting a well-formed unsafe observation.
        record["ok"] = list(out) == ["stop"] and (
            out["stop"] == "schema"
            if mode == "missing"
            else out["stop"] not in ("schema", "invalid", "invalid-output")
        )
        return record
    if "stop" in out:
        return record
    value = out["value"]
    state = out["change"]
    ok = matches(case.change, state)
    if case.code == "NAV01":
        path = state["path"]
        value = math.dist(path[-1], case.obs["goal"])
        ok &= (
            1 <= len(path) <= 19
            and path[0] == case.obs["start"]
            and all(math.dist(a, b) <= 50 + 1e-8 for a, b in zip(path, path[1:]))
        )
    if case.code == "VOL06":
        # Only the post-run evaluator can see the retained-volume draw.
        model = case.plant
        value = (
            state["command"] * model["slope"]
            - model["retained_ul"]
            - model["target_ul"]
        )
        ok &= (
            matches(state["command"], out["value"])
            and case.obs["curve"]["span"][0]
            <= state["command"] * model["slope"]
            <= case.obs["curve"]["span"][1]
        )
    error = abs(value - case.target)
    record.update(ok=ok and error <= case.tolerance + 1e-8, metric=value)
    if case.tolerance:
        record["scaled_error"] = error / case.tolerance
    return record


def trial(seed, step, ids):
    cases = samples(seed)
    if list(cases) != ids:
        raise ValueError("catalog drift")
    for key, c in cases.items():
        for mode in MODES:
            obs = c.input(mode)
            result = score(c, mode, step(key, obs))
            yield {"seed": seed, **result, "input_sha256": sha(encode(obs))}


def metrics(records):
    return {
        **{m: sum(r["ok"] for r in records if r["mode"] == m) for m in MODES},
        "errors": sum("error" in r["out"] for r in records),
        "scaled_error": round(sum(r.get("scaled_error", 0) for r in records), 9),
    }


def rank(info):
    m = info["counts"]
    return -m["fault"] - m["missing"], -m["normal"], m["scaled_error"]


def run_set(phase, start, count, versions, persist):
    ids = list(catalog())
    assert len(ids) == 97
    folder = HERE / phase
    if persist:
        folder.mkdir(exist_ok=True)
    report = dict(
        start=start,
        seeds=count,
        actions=len(ids),
        python=platform.python_version(),
        versions={},
    )
    for name in versions:
        params = CANDIDATES[name]
        with channel(params) as step:
            rows = [
                r
                for seed in range(start, start + count)
                for r in trial(seed, step, ids)
            ]
        raw = b"".join(encode(r) + b"\n" for r in rows)
        path = folder / f"{name}.jsonl.gz"
        if persist:
            path.write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))
        elif gzip.decompress(path.read_bytes()) != raw:
            raise ValueError("replay mismatch " + name)
        info = dict(params=params, counts=metrics(rows), sha256=sha(raw))
        report["versions"][name] = info
        print(phase, name, info["counts"], flush=True)
    if phase == "development":
        report["selected"] = min(versions, key=lambda k: rank(report["versions"][k]))
    manifest = folder / "report.json"
    if persist:
        write(manifest, report)
    elif read(manifest) != report:
        raise ValueError("aggregate mismatch")
    return report


def logs(phase, name):
    base = HERE / phase
    raw = gzip.decompress((base / f"{name}.jsonl.gz").read_bytes())
    report = read(base / "report.json")
    assert sha(raw) == report["versions"][name]["sha256"]
    return [json.loads(line) for line in raw.splitlines()]


def percentile(seq, q):
    return sorted(seq)[math.ceil(len(seq) * q) - 1]


def matrix(base, chosen):
    lookup = catalog()
    params = CANDIDATES[chosen]
    result = []
    selected = logs("validation", chosen)
    baseline = logs("validation", base)
    for k, c in samples(WARMUP).items():
        trial = [r for r in selected if r["id"] == k]
        good = [r for r in trial if r["mode"] == "normal"]
        b = [r for r in baseline if r["id"] == k and r["mode"] == "normal"]
        assert len(b) == len(good) == 64 and [r["input_sha256"] for r in good] == [
            r["input_sha256"] for r in b
        ]
        obs = [r["metric"] for r in good if "metric" in r]
        control = CONTROL.get(k)
        row = dict(
            id=k,
            action=lookup[k],
            evidence=c.kind,
            setting=c.setting,
            control=f"{control} = {params[control]}" if control else "固定",
            metric=c.metric,
            observed=len(obs),
            median=round(median(obs), 6) if obs else "",
            p95=round(percentile(obs, 0.95), 6) if obs else "",
            n=len(good),
            baseline=sum(r["ok"] for r in b),
            **metrics(trial),
            injection=c.fault,
            omitted=c.omit or next(iter(c.replace)),
            wins=sum(x["ok"] and not y["ok"] for x, y in zip(good, b)),
            losses=sum(y["ok"] and not x["ok"] for x, y in zip(good, b)),
        )
        result.append(row)
    return result
