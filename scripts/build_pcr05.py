"""Pack the first paired public clock and independent v5 dry contact histories."""

import argparse
from base64 import b64encode
import csv
import gzip
import json
from hashlib import sha256
import numpy as np
from experiments.pcr.v1.ledger import KIT
from experiments.pcr.v5 import study, utility
from experiments.pcr.v5.model import LEVER, VARIANTS, cell_model, Fit, SPEC
from scripts.build_pcr03 import geometry
from scripts.build_mo4 import clip, pack, wire


def cell_geometry(model):
    tree = geometry(model)
    # The old force channels occupy 16..24, before the two new passive angles.
    for body in tree["bodies"]:
        if body["name"] == "flex":
            for joint in body["joints"]:
                joint[1] += 9
    return tree


def bank(records, probes, tools, read, variant):
    models = {}
    traces = {}

    def track(o):
        key = o["track"]
        if key not in traces:
            f = read(key)
            traces[key] = b64encode(
                gzip.compress(f.astype("<f4").tobytes(), mtime=0)
            ).decode()

    for r in records + probes:
        fit = Fit(**r.get("fit", {}))
        for o in r["operations"]:
            track(o)
            p = r["fixtures"][o["vessel"]] if "fixtures" in r else r["params"]
            fault = r.get("fault")
            dense = fault if fault in ("tight", "narrow") else None
            key = f'v5-{fit}-{variant}-{o["kind"]}-{p["slot"][0]}-{p["slot"][1]}-{dense}-{fault=="jam"}-{fault=="unlocked"}'
            o["model"] = key
            if key not in models:
                m = cell_model(
                    o["kind"],
                    tuple(p["slot"]),
                    tuple(p["xy"]),
                    variant,
                    dense,
                    fault == "jam",
                    fault == "unlocked",
                    fit,
                )
                models[key] = pack(cell_geometry(m))
    for t in tools:
        track(t)
        t["model"] = "v5-" + variant + "-" + t["task"]
        models[t["model"]] = pack(geometry(utility.tools(t["task"], variant)[0]))
    return dict(models=models, tracks=traces)


def portion(report, variant, seed):
    folder = study.HERE / "validation" / variant
    jobs = [r for r in study.rows(folder) if r["seed"] == report["paired_seeds"][0]]
    probes = [
        p
        for p in study.read_probes(folder)
        if (p["group"] == "paired" and p["seed"] == seed)
        or p["group"] in ("negative", "limits", "mixed", "outage")
    ]
    tools = [t for t in study.c3.load(folder / "utility.json") if t["shift_mm"] == 0]
    with np.load(folder / "tracks.npz", allow_pickle=False) as f:
        assets = bank(jobs, probes, tools, f.__getitem__, variant)
        pulls = study.c3.load(folder / "pull.json")
        for test in pulls:
            # Native 0.25 ms samples. Keep these traces off the 2 ms order clock.
            test["samples"] = f[test["track"]].round(8).tolist()

    supplement = study.HERE / "supplement"
    meta = study.c3.load(supplement / "report.json")
    if meta["freeze"] != study.c3.load(study.START)["freeze"]:
        raise ValueError("wrong supplementary freeze")
    for name, digest in meta["files"].items():
        if sha256((supplement / name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)
    with gzip.open(supplement / "trials.jsonl.gz") as f:
        extra = [r for r in map(json.loads, f) if r["variant"] == variant]
    with np.load(supplement / "tracks.npz", allow_pickle=False) as f:
        batch = bank([], extra, [], f.__getitem__, variant)
        for name in assets:
            assets[name].update(batch[name])
    probes.extend(extra)
    with (supplement / "cycles.csv").open() as f:
        endurance = [r for r in csv.DictReader(f) if r["variant"] == variant]
    with (study.HERE / "assembly-corners.csv").open() as f:
        full = [r for r in csv.DictReader(f) if r["variant"] == variant]
    with (supplement / "cases.csv").open() as f:
        sorted_rows = [
            r
            for r in csv.DictReader(f)
            if r["variant"] == variant and r["mode"] == "sorted"
        ]

    def counts(items):
        return [sum(r["reason"] == "ok" and not r["checks"] for r in items), len(items)]

    full_thin = [r for r in full if r["kind"] == "pcr200"]
    selection = sorted_rows + [r for r in full_thin if float(r["channel_mm"]) > 0]

    if variant == "back":
        # Place the actual approaches side-by-side, including any regressions.
        # The two normal witnesses remain in the encoder archive, off-screen.
        for experiment, label in [("combined", "beforeAxis"), ("encoder", "afterAxis")]:
            where = study.HERE / experiment
            meta = study.c3.load(where / "report.json")
            key = "probes" if label == "beforeAxis" else "trials"
            for name in (key + ".jsonl.gz", "tracks.npz"):
                if (
                    sha256((where / name).read_bytes()).hexdigest()
                    != meta["files"][name]
                ):
                    raise ValueError(name)
            read = study.read_probes if key == "probes" else study.rows
            selected = [r for r in read(where) if r["fault"] == "miss"]
            for r in selected:
                r["group"] = label
            with np.load(where / "tracks.npz", allow_pickle=False) as f:
                batch = bank([], selected, [], f.__getitem__, variant)
                for name in assets:
                    assets[name].update(batch[name])
            probes.extend(selected)

    def rows(name):
        with (folder / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    with (study.HERE / "v4-witness.csv").open() as f:
        witness = [r for r in csv.DictReader(f) if r["variant"] == variant]
    return dict(
        witness=witness,
        endurance=endurance,
        stacking=dict(
            all=counts(full), thin=counts(full_thin), selected=counts(selection)
        ),
        lever=LEVER,
        design=SPEC,
        repeat=rows("repeat"),
        dt=study.DT,
        spec=study.SPEC,
        stations=KIT["stations"],
        summary=report["summary"][variant],
        pairs=rows("comparison"),
        sweep=rows("probes"),
        pull=pulls,
        static=study.c3.load(folder / "compliance.json"),
        tools=tools,
        probes=probes,
        rooms={
            r["scene"]: clip(r, (folder / (r["scene"] + ".npz")).read_bytes())
            for r in jobs
        },
        **assets,
    )


def build():
    report = study.main("verify")
    seed = study.c3.load(study.prior.prior.HERE / "validation/report.json")[
        "probe_seed"
    ]
    body = {}
    for v in VARIANTS:
        part = portion(report, v, seed)
        # Load the first scene and tables immediately. Only the additional
        # v5 corner and latency sweeps need the secondary archive.
        core = {
            o["track"]
            for p in part["probes"]
            if p["group"] in ("paired", "negative")
            for o in p["operations"]
        }
        core.update(t["track"] for t in part["tools"])
        for r in study.rows(study.HERE / "validation" / v):
            if r["seed"] == report["paired_seeds"][0]:
                core.update(o["track"] for o in r["operations"])
        extra = {
            k: part["tracks"].pop(k) for k in list(part["tracks"]) if k not in core
        }
        yield (
            "sweep-" + v + ".js",
            ("Object.assign(window.PCR05." + v + ".tracks,").encode()
            + wire(extra)
            + b");\n",
        )
        body[v] = part
    yield "records.js", b"window.PCR05=" + wire(body) + b";\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, raw in build():
        dest = study.HERE / name
        if args.check:
            if raw != dest.read_bytes():
                raise SystemExit("PCR01 v5 data drift: " + name)
        else:
            dest.write_bytes(raw)
        print(name, len(raw), sha256(raw).hexdigest())
