"""Public reproducible benchmark. All outputs are write-once."""

from pathlib import Path
from importlib import import_module
from random import SystemRandom
import gzip
import sqlite3
import sys
import json

from experiments.p1.v1 import run as prior
from . import review, score, assembly

HERE = Path(__file__).resolve().parent
VAL = HERE / "validation"
b = prior.b
verify = prior.verify
read = prior.read


def design(dev):
    for task, (module, n, k) in score.GROUPS.items():
        for mode in (*module.GOOD, *module.FAULT):
            for _ in range(4 if dev else n if mode in module.GOOD else k):
                yield task, mode


def signature(version):
    lib = assembly.LIB
    files = [
        *HERE.glob("*.py"),
        HERE / "PROTOCOL.md",
        HERE / "policies" / f"{version}.py",
        lib / "bench-v1-cad.json",
        lib / "diy-layout-b.json",
        lib / "bench-v1.csv",
        lib / "diy-v1.csv",
        b.ROOT / "experiments/p0/diy/layout.py",
        b.ROOT / "experiments/p0/diy/estimate.py",
    ]
    return dict(
        version=version,
        files={str(p.relative_to(b.ROOT)): b.digest(p) for p in sorted(files)},
        earlier=prior.signature("adaptive"),
        sqlite=sqlite3.sqlite_version,
    )


def check(folder):
    inputs = read(folder / "freeze.json")["inputs"]
    version = inputs["version"]
    verify(inputs == json.loads(json.dumps(signature(version))))
    return version


def cases(folder):
    version = check(folder)
    sample = read(folder / "sample.json")
    verify(sample["freeze"] == b.digest(folder / "freeze.json"))
    seeds = sample["seeds"]
    tasks = list(design(folder != VAL))
    verify(len(tasks) == len(seeds) == len(set(seeds)))
    if folder == VAL:
        verify(all(2**46 <= s < 2**47 for s in seeds))
    else:
        verify(seeds == list(range(852000, 852000 + len(tasks))))
    return [
        dict(task=t, mode=m, seed=s, version=version) for (t, m), s in zip(tasks, seeds)
    ]


def execute(folder):
    plan = cases(folder)
    with (
        (folder / "rows.jsonl.gz").open("xb") as f,
        gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as stream,
    ):
        for case in plan:
            p = import_module(f"{__package__}.policies.{case['version']}")
            data = score.GROUPS[case["task"]][0].run(p, case["seed"], case["mode"])
            stream.write(
                (json.dumps(dict(case, data=data), allow_nan=False) + "\n").encode()
            )
    return audit(folder, save=True)


def audit(folder=VAL, save=False):
    expected = cases(folder)
    rows = b.read(folder / "rows.jsonl.gz")
    for a, c in zip(expected, rows, strict=True):
        verify(all(c[k] == v for k, v in a.items()))
    report = score.report(rows, folder != VAL)
    report.update(
        rows=b.digest(folder / "rows.jsonl.gz"), sample=b.digest(folder / "sample.json")
    )
    if save:
        b.write(folder / "results.json", report)
    else:
        verify(report == read(folder / "results.json"))
    return report


def main(cmd, version=None):
    if cmd == "audit":
        return audit(VAL if version is None else HERE / version)
    version = version or "adaptive"
    folder = HERE / version if cmd == "dev" else VAL
    if cmd in ("dev", "freeze"):
        assembly.inventory()
        verify(not review.fit_report()["penetration"])
        if cmd == "freeze":
            result = audit(HERE / version)
            verify(
                not result["danger"]
                and all(
                    d["blocked"][0] == d["blocked"][1] for d in result["tasks"].values()
                )
            )
        folder.mkdir()
        b.write(folder / "freeze.json", dict(**b.stamp(), inputs=signature(version)))
        if cmd == "freeze":
            return
    if cmd in ("dev", "draw"):
        check(folder)
        n = len(list(design(folder != VAL)))
        seeds = (
            SystemRandom().sample(range(2**46, 2**47), n)
            if folder == VAL
            else list(range(852000, 852000 + n))
        )
        b.write(
            folder / "sample.json",
            dict(**b.stamp(), freeze=b.digest(folder / "freeze.json"), seeds=seeds),
        )
        if cmd == "draw":
            return
    if cmd not in ("dev", "run"):
        raise ValueError(cmd)
    return execute(folder)


if __name__ == "__main__":
    result = main(*sys.argv[1:])
    if result:
        print(
            result["danger"],
            {
                k: (x["normal"], x["blocked"], x.get("pass"))
                for k, x in result["tasks"].items()
            },
        )
