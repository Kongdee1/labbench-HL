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

from ..v4 import study as prior
from ..v3 import audit as old
from dataclasses import asdict
from .model import fit_for, SENSOR
from .strength import margins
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
        ROOT / "tests/test_pcr05.py",
        ROOT / "library/parts/pcr-v5.csv",
        prior.LOCK,
        prior.START,
        *(prior.HERE / p / "report.json" for p in ("development", "validation")),
    ]
    return {str(p.relative_to(ROOT)): c3.sha(p.read_bytes()) for p in inputs}


def matrix(phase, seed, v):
    baseline = prior.HERE / phase / v
    ref = rows(baseline)
    original = read_probes(baseline)
    jobs = [
        (r["seed"], r["scene"], phase == "validation" and r["seed"] == ref[0]["seed"])
        for r in ref
    ]
    tests = [
        (
            r["seed"],
            r["kind"],
            r["zone"],
            r["fault"],
            r["loads"],
            r["group"],
            "nominal",
            SENSOR["delay_ms"],
        )
        for r in original
    ]
    if phase == "validation":
        for k in SPEC["rack"]:
            for pair in SPEC["loads"]["pairs"]:
                for fit, delay in [
                    ("nominal", 0),
                    ("nominal", 0.5),
                    ("nominal", 1),
                    ("nominal", 2),
                    ("tight", 1),
                    ("loose", 1),
                    ("tight", 2),
                    ("loose", 2),
                ]:
                    tests.append(
                        (seed, k, "middle", "load", pair, "limits", fit, delay)
                    )
                for i in range(3):
                    tests.append(
                        (seed + i + 1, k, "middle", "load", pair, "mixed", "mixed", 1)
                    )
            for fault, delay in [("loss", 1), ("lag", 4)]:
                tests.append(
                    (
                        seed,
                        k,
                        "middle",
                        fault,
                        SPEC["loads"]["nominal"],
                        "outage",
                        "nominal",
                        delay,
                    )
                )
    tools = [(r["task"], r["shift_mm"]) for r in c3.load(baseline / "utility.json")]
    return ref, original, jobs, tests, tools


def trial(args):
    variant, seed, scene, record = args
    job = RackTrial(seed, scene, variant, record)
    r = job.play()
    r["checks"] = check(r, job.tracks, job.pixels)
    prior.prior.before.labels(r, job.tracks)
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
    variant, seed, kind, zone, fault, loads, group, label, delay = args
    fit = fit_for(label, seed)
    c = Cell(kind, fixture(seed, kind, zone), variant, loads, fault, fit, delay)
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
        fit=asdict(fit),
        fit_name=label,
        delay_ms=delay,
        steps=t,
        operations=ops,
    )
    r["checks"] = check(r, tracks)
    prior.prior.before.labels(r, tracks)
    return r, tracks, {}


def peak(r, key, action=None):
    return max(
        (op[key] for op in r["operations"] if not action or op["op"] == action),
        default=0,
    )


def totals(ref, original, records, probes, tools, pulls, static, repeat):
    paired = []
    for r, v in zip(records, ref, strict=True):
        t = old.compare(r, v)
        t["v5"] = t.pop("v3")
        t["v4"] = t.pop("v2")
        t["v5_s"] = t.pop("v3_s")
        t["v4_s"] = t.pop("v2_s")
        t.update(
            stress_MPa=peak(r, "stress_MPa"),
            **margins(peak(r, "stress_MPa")),
            keeper_N=peak(r, "keeper_N"),
            deflection_mm=peak(r, "deflection_mm"),
            reaction_N=peak(r, "reaction_N"),
        )
        paired.append(t)
    closed = [t for t in paired if t["v4"] == t["v5"] == "closed"]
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
        v = original[i] if i < len(original) else None
        last = r["operations"][-1]
        controls.append(
            dict(
                group=r["group"],
                fit=r["fit_name"],
                delay_ms=r["delay_ms"],
                stress_MPa=peak(r, "stress_MPa"),
                **margins(peak(r, "stress_MPa")),
                trigger_ms=max(
                    (
                        (o["trigger_tick"] - o["snap_tick"]) / 16
                        for o in r["operations"]
                        if o["trigger_tick"] is not None and o["snap_tick"] is not None
                    ),
                    default=None,
                ),
                v4_deflection_mm=peak(v, "deflection_mm") if v else None,
                v4_tool_N=peak(v, "tool_N") if v else None,
                seed=r["seed"],
                kind=r["kind"],
                zone=r["zone"],
                fault=r["fault"],
                open_N=r["loads"][0],
                close_N=r["loads"][1],
                v4=v["operations"][-1]["reason"] if v else "",
                v5=last["reason"],
                op=last["op"],
                pair=last["unexpected"],
                v4_reaction_N=peak(v, "reaction_N") if v else None,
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

    def flags(a):
        return dict(
            n=len(a),
            motion=sum(c["v5"] == "ok" for c in a),
            yield_ok=sum(c["strength_ok"] for c in a),
            fatigue_ok=sum(c["fatigue_ok"] for c in a),
            joint=sum(
                c["v5"] == "ok"
                and c["strength_ok"]
                and c["fatigue_ok"]
                and not c["checks"]
                for c in a
            ),
            max_MPa=max((c["stress_MPa"] for c in a), default=None),
        )

    load_cases = [
        c
        for c in controls
        if c["group"] == "paired"
        and c["zone"] == "middle"
        and c["fault"] in ("load", "normal")
    ]
    stats = dict(
        design=flags(load_cases),
        extra={
            key: flags([c for c in controls if c["group"] == key])
            for key in ("fresh", "limits", "mixed")
        },
        outages=sum(c["group"] == "outage" and c["v5"] == "stale" for c in controls),
        repeat_returns=sum(i["op"] == "return" and i["reason"] == "ok" for i in repeat),
        repeat_cycles=sum(i["op"] == "close" and i["reason"] == "ok" for i in repeat),
        job_max_MPa=max(p["stress_MPa"] for p in paired),
        jobs=len(paired),
        closed=len(closed),
        held=sum(p["v5"] != "closed" for p in paired),
        failed=sum(bool(p["differences"] or p["checks"]) for p in paired),
        seconds={
            k: round(sum(p[k] for p in closed) / len(closed), 6) if closed else None
            for k in ("v4_s", "v5_s", "delta_s")
        },
        operations=len(actions),
        reasons=dict(Counter(o["reason"] for o in actions)),
        controls=len(controls),
        control_errors=sum(bool(c["checks"]) for c in controls),
        baseline=distribution("paired", "v4"),
        loads=distribution("paired", "v5"),
        fresh=distribution("fresh", "v5"),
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
            ("repeat", repeat),
            ("compliance", static),
        )
    }
    return stats, tables


def evaluate(phase, seed, source, policy, replay=False):
    output = HERE / phase
    files = {}

    def save(name, raw):
        (output / name).parent.mkdir(exist_ok=True, parents=True)
        files[name] = c3.artifact(output / name, raw, replay)

    summary = {}
    with ProcessPoolExecutor(max_workers=7) as pool:
        for v in VARIANTS:
            ref, orig, jobs, tests, tools = matrix(phase, seed, v)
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
            repeat = [
                x
                for items in pool.map(
                    bench.repeat,
                    [
                        (v, k, seed, 24 if phase == "validation" else 3)
                        for k in SPEC["rack"]
                    ],
                )
                for x in items
            ]
            store("repeat.json", c3.document(repeat))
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
                ref, orig, records, probes, tools_out, pulls, static, repeat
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
        sensor=SENSOR,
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
    for v in VARIANTS:
        ref, orig, jobs, tests, tools = matrix(phase, seed, v)
        p = folder / v
        repeat = c3.load(p / "repeat.json")
        records, probes = rows(p), read_probes(p)
        tools_out, pulls, static = [
            c3.load(p / (name + ".json")) for name in ("utility", "pull", "compliance")
        ]
        if [(r["seed"], r["scene"]) for r in records] != [j[:2] for j in jobs]:
            raise ValueError("jobs")
        if [
            (
                r["seed"],
                r["kind"],
                r["zone"],
                r["fault"],
                r["loads"],
                r["group"],
                r["fit_name"],
                r["delay_ms"],
            )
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
        stats, tables = totals(
            ref, orig, records, probes, tools_out, pulls, static, repeat
        )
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
            or r["repeat_returns"] != 2
            or r["design"]["motion"] != 10
            for r in dev["summary"].values()
        ):
            raise ValueError("inspect failures")
        if dev["summary"]["back"]["design"]["joint"] != 10:
            raise ValueError("inspect main material")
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
                    seed=9000000000 + secrets.randbelow(100000000),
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
