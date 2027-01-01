"""Regression on archived jobs and original probes, followed by a fresh dry fixture matrix."""

from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from collections import Counter
import io
from pathlib import Path
import secrets
import sys
import numpy as np

from .. import study as first
from ..study import c3, ROOT, mo4
from ..cell import perturb
from ..audit import audit, probe_checks, SEQUENCE
from .monitor import MonitoredCell, MonitoredTrial

HERE = Path(__file__).resolve().parent
OLD = first.HERE / "validation"
OUT = HERE / "validation"
LOCK = HERE / "freeze.json"


def config():
    with redirect_stdout(io.StringIO()):
        first.main("verify")
    paths = sorted(HERE.glob("*.py")) + [
        HERE / "PROTOCOL.md",
        ROOT / "tests/test_pcr02_monitor.py",
        first.LOCK,
        first.START,
        OLD / "report.json",
    ]
    return {str(p.relative_to(ROOT)): c3.sha(p.read_bytes()) for p in paths}


def simulate(args):
    seed, scene, record = args
    job = MonitoredTrial(seed, scene, record)
    r = job.play()
    r["checks"] = audit(r, job.pixels, job.tracks)
    first.labels(r, job.tracks)
    if job.pixels is not None:
        r["image"] = f"gel-{seed}-{scene}.png"
    return r, job.tracks, mo4.replay(job.w) if record else None


def regression(args):
    r, tracks, blob = simulate(args)
    return r, c3.sha(blob) if blob else None


def probe(args):
    seed, kind, fault = args
    cell = MonitoredCell(kind, perturb(seed, kind))
    ops = []
    tracks = []
    t = 0
    for i, name in enumerate(SEQUENCE):
        f = []
        for _ in cell.run(name, fault, f):
            pass
        tracks.append(np.asarray(f, dtype=np.float32))
        ops.append(dict(index=i, t=t, station="fixture", vessel=kind, **cell.last))
        t += cell.last["steps"]
        if cell.last["reason"] != "ok":
            break
    row = dict(
        seed=seed, kind=kind, fault=fault, params=cell.params, steps=t, operations=ops
    )
    row["checks"] = probe_checks(row, tracks)
    first.labels(row, tracks)
    return row, tracks


def evaluate(start, replay):
    def save(name, blob):
        return c3.artifact(OUT / name, blob, replay)

    ref, jobs, old = first.matrix("validation", c3.load(first.START)["probe_seed"])
    fresh = first.matrix("validation", start["seed"])[2]
    archive = first.rows(OLD)
    original = c3.load(OLD / "report.json")
    data = {}
    comparisons = []
    controls = []
    with ProcessPoolExecutor(max_workers=6) as pool:
        for base, before, (r, room) in zip(
            ref, archive, pool.map(regression, jobs), strict=True
        ):
            pair = first.compare(r, base)
            same = r == before and (
                not room or room == original["files"][r["scene"] + ".npz"]
            )
            row = dict(
                **pair, unchanged=same, record_sha=c3.sha(c3.wire(r)), room_sha=room
            )
            comparisons.append(row)
            if not same:
                save(f'difference-{r["seed"]}-{r["scene"]}.json', c3.document(r))
            print(r["seed"], r["scene"], same, r["checks"], flush=True)
        for i, (r, tracks) in enumerate(pool.map(probe, old + fresh)):
            r["group"] = "repeat" if i < len(old) else "fresh"
            controls.append(r)
            for o, f in zip(r["operations"], tracks, strict=True):
                data.setdefault(o["track"], f)
    raw = io.BytesIO()
    np.savez_compressed(raw, **data)
    files = {
        "contacts.npz": save("contacts.npz", raw.getvalue()),
        "probes.json": save("probes.json", c3.document(controls)),
        "comparison.csv": save("comparison.csv", c3.csv_bytes(comparisons)),
    }
    report = dict(
        **start,
        files=files,
        unchanged=sum(r["unchanged"] for r in comparisons),
        jobs=len(jobs),
        checked=sum(not (r["checks"] or r["differences"]) for r in comparisons),
        python=first.platform.python_version(),
        numpy=np.__version__,
        mujoco=first.mj.__version__,
        dt_s=first.DT,
        substeps=first.SUB,
    )
    report.update(summary(controls))
    files["probes.csv"] = save("probes.csv", table(controls))
    save("report.json", c3.document(report))


def table(rows):
    def item(r):
        o = r["operations"][-1]
        first_hit = o.get("first_contact", {})
        return dict(
            group=r["group"],
            seed=r["seed"],
            kind=r["kind"],
            fault=r["fault"],
            reason=o["reason"],
            ticks=r["steps"],
            hit_step=first_hit.get("tick"),
            substep=first_hit.get("substep"),
            pair=first_hit.get("pair"),
            issues=" ".join(r["checks"]),
        )

    return c3.csv_bytes(map(item, rows))


def summary(rows):
    res = {}
    for key in ("repeat", "fresh"):
        selection = [r for r in rows if r["group"] == key]
        res[key] = dict(
            count=len(selection),
            failed=sum(bool(r["checks"]) for r in selection),
            reasons=dict(Counter(r["operations"][-1]["reason"] for r in selection)),
        )
    return res


def main(mode):
    files = config()

    def source():
        if c3.git("status", "--porcelain", "--", str(HERE), *files):
            raise ValueError("commit first")
        return c3.git("rev-parse", "HEAD")

    if mode == "freeze":
        return c3.artifact(
            LOCK,
            c3.document(
                dict(source=source(), files=files, policy=c3.sha(c3.wire(files)))
            ),
            False,
        )
    lock = c3.load(LOCK)
    if lock["files"] != files or c3.sha(c3.wire(files)) != lock["policy"]:
        raise ValueError("freeze")
    if mode == "validate":
        c3.artifact(
            OUT / "start.json",
            c3.document(
                dict(
                    source=source(),
                    seed=6300000000 + secrets.randbelow(100000000),
                    freeze=c3.sha(LOCK.read_bytes()),
                )
            ),
            False,
        )
    elif mode not in ("verify", "audit"):
        raise ValueError(mode)
    start = c3.load(OUT / "start.json")
    if start["freeze"] != c3.sha(LOCK.read_bytes()):
        raise ValueError("start")
    if mode != "verify":
        evaluate(start, mode == "audit")
    report = c3.load(OUT / "report.json")
    if any(report[k] != v for k, v in start.items()):
        raise ValueError("origin")
    for name, digest in report["files"].items():
        if c3.sha((OUT / name).read_bytes()) != digest:
            raise ValueError(name)
    rows = c3.load(OUT / "probes.json")
    old = first.matrix("validation", c3.load(first.START)["probe_seed"])[2]
    fresh = first.matrix("validation", start["seed"])[2]
    if [(r["seed"], r["kind"], r["fault"]) for r in rows] != old + fresh:
        raise ValueError("matrix")
    with np.load(OUT / "contacts.npz", allow_pickle=False) as data:
        bank = dict(data)
    if any(c3.sha(f.tobytes()) != k for k, f in bank.items()):
        raise ValueError("samples")
    for r in rows:
        if r["checks"] != probe_checks(r, [bank[o["track"]] for o in r["operations"]]):
            raise ValueError("probes")
    if any(report[k] != v for k, v in summary(rows).items()):
        raise ValueError("counts")
    c3.artifact(OUT / "probes.csv", table(rows), True)
    print(report)
    return report


if __name__ == "__main__":
    main(sys.argv[1])
