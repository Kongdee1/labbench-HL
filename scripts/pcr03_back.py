"""Exploratory addendum. Recompute the same public dry inputs with one extra solid on the head.

Only child processes build the alternative geometry. Recorded files, contact allowances,
forces, interlocks, schedule and scoring are unchanged. Mass/inertia are held fixed.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from experiments.pcr.v3 import model, study, utility
from scripts.pcr03_rib import ARCHIVE, SECTIONS

c3 = study.c3
original_head = model.head
START, END = 23.0, 26.0
WIDTH, HEIGHT, UP = SECTIONS["back"]


def reinforced_head(world, actuators, equalities, at):
    original_head(world, actuators, equalities, at)
    body = world.find("body[@name='head']")
    model.shape(
        body,
        "back_rib",
        ((START + END) / 2, 0, model.HEAD["nose_z"] + UP),
        ((END - START) / 2, WIDTH / 2, HEIGHT / 2),
    )


def child_geometry():
    model.cell_model.cache_clear()
    model.head = utility.head = reinforced_head


def alternate(args):
    batch, job = args
    if batch == "utility":
        r, f = utility.run(*job)
        r["track"] = c3.sha(f.tobytes())
        return r, {}
    r, _, proof = (study.probe if batch == "probes" else study.trial)(job)
    return r, {k: c3.sha(v) for k, v in proof.items()}


def run():
    meta = study.main("verify")
    _, jobs, probes = study.matrix("validation", meta["probe_seed"])
    tools = c3.load(ARCHIVE / "utility.json")
    cases = [
        ("utility", [(r["task"], r["shift_mm"]) for r in tools], tools),
        ("probes", probes, study.read_probes(ARCHIVE)),
        ("orders", jobs, study.rows(ARCHIVE)),
    ]
    result = {}
    with ProcessPoolExecutor(max_workers=7, initializer=child_geometry) as pool:
        for name, inputs, records in cases:
            changed = []
            outputs = pool.map(alternate, [(name, job) for job in inputs])
            for job, ref, (r, proof) in zip(inputs, records, outputs, strict=True):
                if c3.wire(ref) != c3.wire(r) or any(
                    meta["files"][k] != v for k, v in proof.items()
                ):
                    changed.append(dict(input=job, record=r, proof=proof))
            result[name] = dict(
                count=len(inputs), identical=len(inputs) - len(changed), changed=changed
            )
            print(name, len(inputs), len(changed), flush=True)
    return dict(
        purpose="post-hoc replay only. Same public inputs, unchanged mass. No additional independent validation.",
        baseline=c3.sha((ARCHIVE / "report.json").read_bytes()),
        script=c3.sha(Path(__file__).read_bytes()),
        screening=c3.sha((model.HERE / "rib-review.json").read_bytes()),
        start_x_mm=START,
        end_x_mm=END,
        section_mm=[WIDTH, HEIGHT, UP],
        results=result,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    compare = parser.parse_args().check
    c3.artifact(model.HERE / "back-replay.json", c3.document(run()), compare)
