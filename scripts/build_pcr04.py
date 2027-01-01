"""Pack the first paired public clock and independent v4 dry contact histories."""

import argparse
from base64 import b64encode
import csv
import gzip
from hashlib import sha256
import numpy as np
from experiments.pcr.v1.ledger import KIT
from experiments.pcr.v4 import study, utility
from experiments.pcr.v4.model import LEVER, VARIANTS, cell_model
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
        for o in r["operations"]:
            track(o)
            p = r["fixtures"][o["vessel"]] if "fixtures" in r else r["params"]
            fault = r.get("fault")
            dense = fault if fault in ("tight", "narrow") else None
            key = f'{variant}-{o["kind"]}-{p["slot"][0]}-{p["slot"][1]}-{dense}-{fault=="jam"}-{fault=="unlocked"}'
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
                )
                models[key] = pack(cell_geometry(m))
    for t in tools:
        track(t)
        t["model"] = variant + "-" + t["task"]
        models[t["model"]] = pack(geometry(utility.tools(t["task"], variant)[0]))
    return dict(models=models, tracks=traces)


def portion(report, variant, seed):
    folder = study.HERE / "validation" / variant
    jobs = [r for r in study.rows(folder) if r["seed"] == report["paired_seeds"][0]]
    probes = [
        p
        for p in study.read_probes(folder)
        if (p["group"] == "paired" and p["seed"] == seed) or p["group"] == "negative"
    ]
    tools = [t for t in study.c3.load(folder / "utility.json") if t["shift_mm"] == 0]
    with np.load(folder / "tracks.npz", allow_pickle=False) as f:
        assets = bank(jobs, probes, tools, f.__getitem__, variant)
        pulls = study.c3.load(folder / "pull.json")
        for test in pulls:
            # Native 0.25 ms samples. Keep these traces off the 2 ms order clock.
            test["samples"] = f[test["track"]].round(8).tolist()

    def rows(name):
        with (folder / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    return dict(
        lever=LEVER,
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
    seed = study.c3.load(study.prior.HERE / "validation/report.json")["probe_seed"]
    data = {v: portion(report, v, seed) for v in VARIANTS}
    return b"window.PCR04=" + wire(data) + b";\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    dest = study.HERE / "records.js"
    raw = build()
    if parser.parse_args().check:
        if raw != dest.read_bytes():
            raise SystemExit("PCR01 v4 data drift")
    else:
        dest.write_bytes(raw)
    print(sha256(raw).hexdigest())
