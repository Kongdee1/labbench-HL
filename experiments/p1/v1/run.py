"""Run public engineering trials. No hidden evaluation inputs."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from importlib import import_module
from random import SystemRandom
import gzip
import json
import sys
import multiprocessing
from experiments.p0.diy import run as diy
from experiments.p0.v1 import bench as b
from . import device, flow, mass

HERE = Path(__file__).resolve().parent
VAL = HERE / "validation"
GROUPS = {
    "M": (mass.GOOD, mass.FAULT, 64, 16, 63),
    "D": (device.GOOD, device.FAULT, 32, 16, 31),
    "L": (flow.GOOD, flow.FAULT, 12, 4, 11),
    "F": (("normal",), tuple(flow.ORDERS), 24, 4, 23),
}


def design(dev):
    for task, (good, fault, n, k, _) in GROUPS.items():
        for mode in good + fault:
            count = n if mode in good else k
            if dev:
                count = {"M": 6, "D": 6, "L": 2, "F": 3 if mode in good else 1}[task]
            for _ in range(count):
                yield task, mode


def signature(version):
    files = [
        HERE / "PROTOCOL.md",
        HERE / "policies" / f"{version}.py",
        *HERE.glob("*.py"),
        b.ROOT / "library/instruments/v1.json",
    ]
    contact = b.ROOT / "experiments/contact"
    files.extend((contact / "v6").glob("*.py"))
    files.extend(
        [
            contact / "v6/parameters.json",
            contact / "v7/model.py",
            contact / "v7/cycle.py",
        ]
    )
    return dict(
        version=version,
        diy=diy.signature(),
        files={str(x.relative_to(b.ROOT)): b.digest(x) for x in sorted(files)},
        plan=GROUPS,
    )


def work(case):
    task, mode, seed, version = case
    p = import_module(f"{__package__}.policies.{version}")
    if task == "M":
        data = dict(mass=mass.run(p, seed, mode))
    elif task == "D":
        data = dict(device=device.run(p, seed, mode))
    else:
        data = flow.order(p, seed, mode, task == "F")
    return dict(task=task, mode=mode, seed=seed, version=version, **data)


def execute(cases, folder):
    path = folder / "rows.jsonl.gz"
    with (
        ProcessPoolExecutor(6, mp_context=multiprocessing.get_context("spawn")) as pool,
        path.open("xb") as f,
        gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as stream,
    ):
        for i, row in enumerate(pool.map(work, cases), 1):
            stream.write(
                (
                    json.dumps(row, allow_nan=False, default=lambda x: x.item()) + "\n"
                ).encode()
            )
            if i % 50 == 0:
                print(i, len(cases), flush=True)


def read(path):
    return json.loads(path.read_text())


def verify(condition):
    if not condition:
        raise ValueError("Input or record mismatch")


def check_lock(folder):
    lock = read(folder / "freeze.json")
    verify(
        lock["inputs"] == json.loads(json.dumps(signature(lock["inputs"]["version"])))
    )
    return lock["inputs"]["version"]


def cases_for(folder):
    version = check_lock(folder)
    sample = read(folder / "sample.json")
    verify(sample["freeze"] == b.digest(folder / "freeze.json"))
    seeds = sample["seeds"]
    plan = list(design(folder != VAL))
    verify(len(seeds) == len(set(seeds)) == len(plan))
    if folder == VAL:
        verify(all(2**44 <= s < 2**45 for s in seeds))
    else:
        verify(seeds == list(range(751000, 751000 + len(plan))))
    return [(*x, s, version) for x, s in zip(plan, seeds)]


def main(cmd, *args):
    folder = VAL
    if cmd in ("dev", "freeze"):
        version = args[0]
        if cmd == "dev":
            folder = HERE / version
        else:
            from .score import audit

            report = audit(HERE / version)
            verify(not report["danger"] and report["faults_ok"])
        folder.mkdir()
        b.write(folder / "freeze.json", dict(**b.stamp(), inputs=signature(version)))
        if cmd == "freeze":
            return
    if cmd in ("dev", "draw"):
        check_lock(folder)
        n = len(list(design(folder != VAL)))
        seeds = (
            list(range(751000, 751000 + n))
            if cmd == "dev"
            else SystemRandom().sample(range(2**44, 2**45), n)
        )
        b.write(
            folder / "sample.json",
            dict(**b.stamp(), freeze=b.digest(folder / "freeze.json"), seeds=seeds),
        )
        if cmd == "draw":
            return
    if cmd in ("dev", "run"):
        execute(cases_for(folder), folder)
    elif cmd != "audit":
        raise ValueError(cmd)
    from .score import audit

    print(
        json.dumps(
            audit(
                HERE / args[0] if cmd == "audit" and args else folder,
                save=cmd != "audit",
            ),
            indent=1,
        )
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
