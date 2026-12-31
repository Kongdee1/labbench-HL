"""Read-only replay of normal orders to summarize the first observation per ID."""

from collections import Counter, defaultdict
import csv
import io
import math
from statistics import median

from .jobs import ACTIONS, catalog, execute, record
from .run import frozen, logs
from .station import HERE, channel

# C2 counts successful observations on a discrete clock, and VOL06 reports
# the command. Only the independent VOL07 scorer measures volume error.
METRICS = {
    "DOCK04": "承托至解锁间隔（仿真时钟步）",
    "DEV03": "获准取回时的累计查询次数",
    "VOL06": "执行行程（虚拟刻度）",
}


def readings():
    chosen = frozen()
    with channel(chosen) as step:
        for row in logs(chosen):
            if row["mode"] != "normal":
                continue
            job = execute(step, row["job"], row["seed"], **row["settings"])
            if any(row[k] != v for k, v in record(job).items()):
                raise ValueError(f"changed replay for {row['job']} at {row['seed']}")
            if Counter(e["id"] for e in job["trace"]) != row["used"]:
                raise ValueError("changed invocation counts")
            if not row["ok"]:
                raise ValueError("incomplete normal job")
            seen = set()
            for event in job["trace"]:
                code = event["id"]
                if code in seen:
                    continue
                seen.add(code)
                value = event["out"]["value"]
                if type(value) not in (int, float) or not math.isfinite(value):
                    raise ValueError(f"invalid {code} measurement")
                yield code, row["seed"], value


def table():
    with (HERE.parent / "v1/parameters.csv").open(encoding="utf8") as f:
        units = {r["id"]: r["metric"] for r in csv.DictReader(f)}
    values, seeds = defaultdict(list), defaultdict(set)
    for code, seed, value in readings():
        values[code].append(value)
        seeds[code].add(seed)
    stream = io.StringIO()
    out = csv.writer(stream, lineterminator="\n")
    out.writerow(
        ["id", "action", "job", "metric", "n", "seeds", "median", "p95", "min", "max"]
    )
    for code, action in catalog().items():
        data = sorted(values[code])
        n = len(data)
        out.writerow(
            [
                code,
                action,
                ACTIONS[code],
                METRICS.get(code, units[code]),
                n,
                len(seeds[code]),
                median(data),
                data[math.ceil(0.95 * n) - 1],
                data[0],
                data[-1],
            ]
        )
    return stream.getvalue()


if __name__ == "__main__":
    dest = HERE / "measurements.csv"
    text = table()
    if dest.exists():
        if dest.read_text(encoding="utf8") != text:
            raise ValueError("archived observations do not match validated replay")
    else:
        dest.write_text(text, encoding="utf8")
    print(f"{len(ACTIONS)} first-occurrence measurements verified")
