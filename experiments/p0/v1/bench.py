"""Public simulation only. Each worker owns one serial bench-v1 context."""

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib import import_module
import gzip
import json
import multiprocessing
import platform
import subprocess
import sys
import time
import mujoco as mj
import numpy as np
import PIL
from experiments.contact.v2 import run as dock
from experiments.contact.v3.model import PARTS
from experiments.dry_handoff.v1 import trial
from experiments.standard_parts.v1.cell import CONFIG, ROOT, development
from . import orders, rack

HERE = Path(__file__).resolve().parent
BOX = ROOT / "policies/dry_handoff/h2.py"
BASE = ROOT / "experiments/standard_parts/v1/dock_short.py"
NAMES = list(PARTS)
GROUPS = dock.GROUPS["dock"]
FAULTS = ("normal", *orders.RECOVER, *orders.BLOCK)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def fingerprint(versions):
    files = [
        CONFIG,
        BOX,
        BASE,
        HERE / "PROTOCOL.md",
        ROOT / "labbench/workcell.xml",
        ROOT / "labbench/development.toml",
        ROOT / "experiments/contact/v3/parts.toml",
    ]
    for sub in (
        "labbench",
        "benchmark",
        "experiments/contact",
        "experiments/contact/v2",
        "experiments/contact/v3",
        "experiments/dry_handoff/v1",
        "experiments/standard_parts/v1",
    ):
        files.extend((ROOT / sub).glob("*.py"))
    files.extend([HERE / n for n in ("rack.py", "bench.py", "orders.py", "score.py")])
    files.extend(HERE / "policies" / (v + ".py") for v in versions if v != "original")
    return dict(
        files={str(f.relative_to(ROOT)): digest(f) for f in sorted(set(files))},
        versions=versions,
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mj.__version__,
        pillow=PIL.__version__,
    )


def do_dock(seed, group, version):
    path = BASE if version == "original" else HERE / "policies" / (version + ".py")
    with (
        dock.sandbox(path.read_bytes()) as channel,
        dock.fixture("dock", seed, group) as cell,
    ):
        row, moves = dock.trial(cell, channel)
    return dict(row, ok=bool(row["success"]), moves=moves)


def job(spec):
    kind, seed, group, name, versions = spec
    schedule, pin, part = versions

    def policy(v):
        return import_module(".policies." + v, __package__)

    def handle():
        return rack.cycle(
            name, seed, policy(part).register, 0.0005 if kind == "fine" else 0.001
        )

    with development(), TemporaryDirectory() as tmp:
        if kind == "dock":
            result = do_dock(seed, group, pin)
        elif kind in ("rack", "fine"):
            result = handle()
        elif kind == "wire":
            result = orders.execute(
                seed, name, group, policy(schedule).decide, lambda _: dict(ok=True)
            )
        else:
            mode, start = group.split("/") if kind == "box" else name.split("/")[1:]
            scene = trial.sample(seed, mode, start)
            model, data = trial.create(scene)

            def leg(i):
                if i:
                    mj.mj_forward(model, data)
                return trial.run_leg(model, data, scene, i, BOX, digest(BOX), Path(tmp))

            if kind == "box":
                legs = [leg(0)]
                if legs[0]["ok"] and legs[0]["expected"] == "done":
                    legs.append(leg(1))
                result = dict(ok=all(r["ok"] for r in legs), legs=legs)
            elif kind in ("chain", "blocked"):
                name = name.split("/")[0]
                actions = {
                    "issue": lambda: leg(0),
                    "dock": lambda: do_dock(seed, "combined", pin),
                    "handle": handle,
                    "return": lambda: leg(1),
                }
                result = orders.execute(
                    seed, name, group, policy(schedule).decide, lambda e: actions[e]()
                )
            else:
                raise ValueError(kind)
    return dict(
        kind=kind, seed=seed, group=group, name=name, versions=versions, result=result
    )


def dev_cases(versions, keys):
    cases = []
    if "wire" in keys:
        cases.extend(
            ("wire", i, g, "ep15", versions) for i in (804, 805) for g in FAULTS
        )
    if "dock" in keys:
        cases.extend(
            ("dock", i, g, "pin", versions)
            for i in range(821, 845)
            for g in ("reference", "combined")
        )
    if "rack" in keys:
        cases.extend(
            ("rack", i, "shift", n, versions) for i in (851, 852) for n in NAMES
        )
    if "chain" in keys:
        cases.extend(
            ("chain", 861 + i, FAULTS[i % 5], n + "/nominal/A", versions)
            for i, n in enumerate(NAMES)
        )
    return cases


def stamp():
    return dict(
        commit=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, cwd=ROOT
        ).strip(),
        utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    )


def write(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")


def run(cases, path):
    with ProcessPoolExecutor(
        6, mp_context=multiprocessing.get_context("spawn")
    ) as pool:
        with (
            path.open("xb") as f,
            gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as stream,
        ):
            for i, row in enumerate(pool.map(job, cases), 1):
                stream.write(
                    (
                        json.dumps(row, allow_nan=False, default=lambda o: o.item())
                        + "\n"
                    ).encode()
                )
                if i % 50 == 0:
                    print(path.name, i, len(cases), flush=True)


def read(path):
    with gzip.open(path, "rt") as f:
        return [json.loads(line) for line in f]


if __name__ == "__main__":
    label, s, p, r, *keys = sys.argv[1:]
    versions = [s, p, r]
    cases = dev_cases(versions, keys)
    assert cases
    dst = HERE / label
    dst.mkdir()
    write(dst / "lock.json", dict(**stamp(), inputs=fingerprint(versions), cases=cases))
    run(cases, dst / "rows.jsonl.gz")
