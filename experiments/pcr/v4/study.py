"""Write-once public comparison and independently seeded dry probes. No hardware access."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
import gzip
import io
import platform
import secrets
import sys
import numpy as np
import mujoco as mj
from PIL import Image

from ..v3 import study as prior, audit as old
from ..v3.study import c3, mo4, DEV, rows, read_probes
from ..v3.model import ROOT, DT, STEP, SUB, SPEC
from ..v3.cell import fixture
from .model import HERE, SOURCE, VARIANTS
from .trial import RackTrial
from .cell import Cell
from .audit import check
from . import utility, bench

LOCK = HERE / "freeze.json"
START = HERE / "validation/start.json"


def sources():
    with redirect_stdout(io.StringIO()):
        prior.main("verify")
    inputs = sorted(HERE.glob("*.py")) + [
        SOURCE,
        HERE / "PROTOCOL.md",
        ROOT / "tests/test_pcr04.py",
        prior.LOCK,
        prior.START,
        *(prior.HERE / p / "report.json" for p in ("development", "validation")),
    ]
    return {str(p.relative_to(ROOT)): c3.sha(p.read_bytes()) for p in inputs}


def matrix(phase, seed):
    baseline = prior.HERE / phase
    ref = rows(baseline)
    original = read_probes(baseline)
    jobs = [
        (r["seed"], r["scene"], phase == "validation" and r["seed"] == ref[0]["seed"])
        for r in ref
    ]
    tests = [
        (r["seed"], r["kind"], r["zone"], r["fault"], r["loads"], "paired")
        for r in original
    ]
    for k in SPEC["rack"]:
        tests.append(
            (seed, k, "middle", "unlocked", SPEC["loads"]["nominal"], "negative")
        )
        if phase == "validation":
            for n in range(3):
                for load in SPEC["loads"]["pairs"]:
                    tests.append((seed + n, k, "middle", "load", load, "fresh"))
    tools = [(r["task"], r["shift_mm"]) for r in c3.load(baseline / "utility.json")]
    return ref, original, jobs, tests, tools


def trial(args):
    variant, seed, scene, record = args
    job = RackTrial(seed, scene, variant, record)
    r = job.play()
    r["checks"] = check(r, job.tracks, job.pixels)
    prior.before.labels(r, job.tracks)
    proof = {}
    if record:
        proof[scene + ".npz"] = mo4.replay(job.w)
    if job.pixels is not None:
        f = io.BytesIO()
        Image.fromarray(job.pixels).save(f, format="PNG")
        r["image"] = f"image-{seed}-{scene}.png"
        proof[r["image"]] = f.getvalue()
    return r, job.tracks, proof


def probe(args):
    variant, seed, kind, zone, fault, loads, group = args
    c = Cell(kind, fixture(seed, kind, zone), variant, loads, fault)
    ops, tracks, t = [], [], 0
    for i, name in enumerate(old.ORDER):
        frames = []
        for _ in c.run(name, frames=frames):
            pass
        tracks.append(np.asarray(frames, dtype=np.float32))
        ops.append(dict(index=i, t=t, vessel=kind, station="fixture", **c.last))
        t += c.last["steps"]
        if c.last["reason"] != "ok":
            break
    r = dict(
        seed=seed,
        kind=kind,
        params=c.params,
        fault=fault,
        loads=loads,
        zone=zone,
        group=group,
        steps=t,
        operations=ops,
    )
    r["checks"] = check(r, tracks)
    prior.before.labels(r, tracks)
    return r, tracks, {}


def peak(r, key, action=None):
    return max(
        (op[key] for op in r["operations"] if not action or op["op"] == action),
        default=0,
    )


def totals(ref, original, records, probes, tools, pulls, static):
    paired = []
    for r, v in zip(records, ref, strict=True):
        t = old.compare(r, v)
        t["v4"] = t.pop("v3")
        t["v3"] = t.pop("v2")
        t["v4_s"] = t.pop("v3_s")
        t["v3_s"] = t.pop("v2_s")
        t.update(
            keeper_N=peak(r, "keeper_N"),
            deflection_mm=peak(r, "deflection_mm"),
            reaction_N=peak(r, "reaction_N"),
        )
        paired.append(t)
    closed = [t for t in paired if t["v3"] == t["v4"] == "closed"]
    actions = [
        dict(
            seed=r["seed"],
            scene=r["scene"],
            **{k: v for k, v in o.items() if k != "phases"},
        )
        for r in records
        for o in r["operations"]
    ]
    controls = []
    for i, r in enumerate(probes):
        v = original[i] if r["group"] == "paired" else None
        last = r["operations"][-1]
        controls.append(
            dict(
                group=r["group"],
                seed=r["seed"],
                kind=r["kind"],
                zone=r["zone"],
                fault=r["fault"],
                open_N=r["loads"][0],
                close_N=r["loads"][1],
                v3=v["operations"][-1]["reason"] if v else "",
                v4=last["reason"],
                op=last["op"],
                pair=last["unexpected"],
                v3_reaction_N=peak(v, "reaction_N") if v else None,
                open_peak_N=peak(r, "tool_N", "open"),
                close_peak_N=peak(r, "tool_N", "close"),
                keeper_N=peak(r, "keeper_N"),
                reaction_N=peak(r, "reaction_N"),
                deflection_mm=peak(r, "deflection_mm"),
                travel_mm=peak(r, "travel_mm"),
                time_s=r["steps"] * DT,
                checks=" ".join(r["checks"]),
            )
        )

    def distribution(group, key):
        return dict(
            Counter(
                c[key]
                for c in controls
                if c["group"] == group
                and c["zone"] == "middle"
                and c["fault"] in ("normal", "load")
            )
        )

    stats = dict(
        jobs=len(paired),
        closed=len(closed),
        held=sum(p["v4"] != "closed" for p in paired),
        failed=sum(bool(p["differences"] or p["checks"]) for p in paired),
        seconds={
            k: round(sum(p[k] for p in closed) / len(closed), 6) if closed else None
            for k in ("v3_s", "v4_s", "delta_s")
        },
        operations=len(actions),
        reasons=dict(Counter(o["reason"] for o in actions)),
        controls=len(controls),
        control_errors=sum(bool(c["checks"]) for c in controls),
        baseline=distribution("paired", "v3"),
        loads=distribution("paired", "v4"),
        fresh=distribution("fresh", "v4"),
        utility=dict(Counter(t["reason"] for t in tools)),
        witness_errors=sum(not x["ok"] for x in pulls + static),
    )
    tables = {
        name + ".csv": c3.csv_bytes(items)
        for name, items in (
            ("comparison", paired),
            ("actions", actions),
            ("probes", controls),
            ("utility", [{k: v for k, v in t.items() if k != "phases"} for t in tools]),
            ("pull", pulls),
            ("compliance", static),
        )
    }
    return stats, tables


def evaluate(phase, seed, source, policy, replay=False):
    ref, orig, jobs, tests, tools = matrix(phase, seed)
    output = HERE / phase
    files = {}

    def save(name, raw):
        (output / name).parent.mkdir(exist_ok=True, parents=True)
        files[name] = c3.artifact(output / name, raw, replay)

    summary = {}
    with ProcessPoolExecutor(max_workers=7) as pool:
        for v in VARIANTS:
            tracks = {}
            records, probes, tools_out, pulls = [], [], [], []

            def store(name, raw):
                save(v + "/" + name, raw)

            for fn, inputs, group in ((trial, jobs, records), (probe, tests, probes)):
                for r, arrs, proof in pool.map(fn, [(v, *args) for args in inputs]):
                    for k, blob in proof.items():
                        store(k, blob)
                    for o, a in zip(r["operations"], arrs, strict=True):
                        tracks.setdefault(o["track"], a)
                    group.append(r)
                    print(
                        v,
                        r["seed"],
                        r.get("scene", r.get("kind")),
                        r.get("status", r.get("fault")),
                        r["checks"],
                        flush=True,
                    )
            for task, shift in tools:
                t, f = utility.run(task, v, shift)
                t["track"] = c3.sha(f.tobytes())
                tracks[t["track"]] = f
                tools_out.append(t)
            for k in SPEC["rack"]:
                for missing in [False, True]:
                    rec, f = bench.pull(v, k, seed, missing)
                    rec["track"] = c3.sha(f.tobytes())
                    tracks[rec["track"]] = f
                    pulls.append(rec)
            static = [
                bench.compliance(v, n, axis)
                for n in (5, 10, 20, 28)
                for axis in ("bend", "side")
            ]
            buf = io.BytesIO()
            np.savez_compressed(buf, **tracks)
            store("tracks.npz", buf.getvalue())
            for name, group in (("trials", records), ("probes", probes)):
                store(
                    name + ".jsonl.gz",
                    gzip.compress(b"".join(c3.wire(r) + b"\n" for r in group), mtime=0),
                )
            for name, group in (
                ("utility", tools_out),
                ("pull", pulls),
                ("compliance", static),
            ):
                store(name + ".json", c3.document(group))
            summary[v], tables = totals(
                ref, orig, records, probes, tools_out, pulls, static
            )
            for name, raw in tables.items():
                store(name, raw)
            print(v, summary[v], flush=True)
    meta = dict(
        phase=phase,
        source=source,
        policy=policy,
        seed=seed,
        paired_seeds=sorted({r["seed"] for r in ref}),
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mj.__version__,
        pillow=Image.__version__,
        dt=DT,
        substeps=SUB,
        step=STEP,
        near_detent_step=STEP / 4,
        budget=mo4.BUDGET,
        files=dict(files),
        summary=summary,
    )
    save("report.json", c3.document(meta))


def verify(phase, seed, policy):
    folder = HERE / phase
    meta = c3.load(folder / "report.json")
    if (meta["phase"], meta["seed"], meta["policy"]) != (phase, seed, policy):
        raise ValueError("config")
    for name, digest in meta["files"].items():
        if c3.sha((folder / name).read_bytes()) != digest:
            raise ValueError(name)
    ref, orig, jobs, tests, tools = matrix(phase, seed)
    for v in VARIANTS:
        p = folder / v
        records, probes = rows(p), read_probes(p)
        tools_out, pulls, static = [
            c3.load(p / (name + ".json")) for name in ("utility", "pull", "compliance")
        ]
        if [(r["seed"], r["scene"]) for r in records] != [j[:2] for j in jobs]:
            raise ValueError("jobs")
        if [
            (r["seed"], r["kind"], r["zone"], r["fault"], r["loads"], r["group"])
            for r in probes
        ] != tests:
            raise ValueError("samples")
        if [(t["task"], t["shift_mm"]) for t in tools_out] != tools:
            raise ValueError("tools")
        with np.load(p / "tracks.npz", allow_pickle=False) as raw:
            bank = dict(raw)
        if any(
            c3.sha(f.tobytes()) != k or not np.isfinite(f).all()
            for k, f in bank.items()
        ):
            raise ValueError("digest")
        for r in records + probes:
            pix = None
            if r.get("image"):
                with Image.open(p / r["image"]) as im:
                    pix = np.asarray(im)
            if (
                check(r, [bank[o["track"]] for o in r["operations"]], pix)
                != r["checks"]
            ):
                raise ValueError("readout")
        for t in tools_out:
            if len(bank[t["track"]]) != t["steps"] + 1 or t["variant"] != v:
                raise ValueError("tools")
        if len(pulls) != 4 or len(static) != 8:
            raise ValueError("witness")
        for t in pulls:
            f = bank[t["track"]]
            if t["keeper_N"] != f[:, 3:5].max() or t["travel_mm"] != f[:, 2].max():
                raise ValueError("pull")
        stats, tables = totals(ref, orig, records, probes, tools_out, pulls, static)
        if stats != meta["summary"][v]:
            raise ValueError("summary")
        for name, data in tables.items():
            c3.artifact(p / name, data, True)
        del bank
    return meta


def main(mode):
    files = sources()
    policy = c3.sha(c3.wire(files))

    def clean():
        if c3.git("status", "--porcelain", "--", str(HERE), *files):
            raise ValueError("commit first")
        return c3.git("rev-parse", "HEAD")

    if mode == "development" and not LOCK.exists():
        evaluate(mode, DEV, clean(), policy)
        return verify(mode, DEV, policy)
    dev = verify("development", DEV, policy)
    if mode == "freeze":
        if any(
            r["failed"]
            or r["control_errors"]
            or r["witness_errors"]
            or r["utility"] != {"ok": 8}
            for r in dev["summary"].values()
        ):
            raise ValueError("inspect failures")
        return c3.artifact(
            LOCK,
            c3.document(
                dict(source=clean(), files=files, policy=policy, development=dev)
            ),
            False,
        )
    lock = c3.load(LOCK)
    if (lock["policy"], lock["development"], lock["files"]) != (policy, dev, files):
        raise ValueError("frozen inputs")
    stamp = c3.sha(LOCK.read_bytes())
    if mode == "validate":
        c3.artifact(
            START,
            c3.document(
                dict(
                    freeze=stamp,
                    source=clean(),
                    seed=8000000000 + secrets.randbelow(100000000),
                )
            ),
            False,
        )
    elif mode not in ("verify", "audit"):
        raise ValueError(mode)
    start = c3.load(START)
    if start["freeze"] != stamp:
        raise ValueError("stamp")
    if mode == "audit":
        evaluate("development", DEV, dev["source"], policy, True)
    if mode != "verify":
        evaluate("validation", start["seed"], start["source"], policy, mode == "audit")
    report = verify("validation", start["seed"], policy)
    if report["source"] != start["source"]:
        raise ValueError("source")
    print(report["summary"])
    return report


if __name__ == "__main__":
    main(sys.argv[1])
