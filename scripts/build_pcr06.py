"""Pack exact dry runs for the browser. Serve any other archived run by ID on loopback."""

import argparse
from base64 import b64encode
from copy import deepcopy
from functools import lru_cache
import gzip
import numpy as np
from experiments.pcr.v1.ledger import KIT
from experiments.pcr.v5 import study as previous
from experiments.pcr.v5.model import Fit, cell_model
from experiments.pcr.v5.utility import tools
from experiments.pcr.v6 import study as s
from experiments.pcr.v6.cell import Cell
from experiments.pcr.v6.model import CFG, HERE, make
from scripts.build_pcr05 import cell_geometry, geometry
from scripts.build_mo4 import clip, wire

PHASES = ("public", "independent", "v5")
GROUPS = (
    "probes",
    "trials",
    "shift",
    "drive",
    "wear",
    "repeat",
    "aging",
    "corners",
    "utility",
)


def directory(phase, v, group):
    if phase == "v5":
        return previous.HERE / "validation" / v
    return s.root(phase, v) / ("witness" if group == "utility" else group)


@lru_cache(maxsize=5)
def records(phase, v, label):
    folder = directory(phase, v, label)
    if phase == "v5":
        if label == "utility":
            return s.c3.load(folder / "utility.json")
        return {"trials": previous.rows, "probes": previous.read_probes}[label](folder)
    if label == "utility":
        return s.c3.load(folder / "results.json")["utility"]
    return s.unpack(folder / "records.jsonl.gz")


def select_tracks(folder, operations):
    need = {o["track"] for o in operations}
    bank = {}
    for path in sorted(folder.glob("tracks*.npz")):
        with np.load(path, allow_pickle=False) as archive:
            for k in need.intersection(archive.files):
                bank[k] = archive[k]
                if s.c3.sha(bank[k].tobytes()) != k:
                    raise ValueError("track")
                need.remove(k)
        if not need:
            break
    if need:
        raise ValueError("missing tracks")
    return bank


def export_model(m, v6):
    tree = cell_geometry(m)
    if v6:
        # The motion of the removable mount is measured in the simulation. The
        # replay presents it as a pose, without adding any joint to the solver.
        for frame in tree["bodies"]:
            if frame["name"] in ("datum", "carriage_base"):
                frame["joints"].append(["free", 50, 0, [0, 0, 0]])
        for name in ("left", "right"):
            tree["geoms"].append(
                dict(
                    name="mark_" + name,
                    parent="datum",
                    type="cylinder",
                    size=[0.65, 0.12, 0],
                    pos=(1000 * m.site(name).pos).tolist(),
                    quat=[1, 0, 0, 0],
                )
            )
    return tree


def package(r, bank, phase, v, blob=None):
    """Float32 samples keep their archive digest. Zero-motion denials have only a parked snapshot."""
    models = {}
    traces = {}
    old = phase == "v5"
    r = deepcopy(r)
    if "task" in r:
        r = dict(
            operations=[dict(r, t=0, op=r["task"], kind=r["task"], index=0)],
            steps=r["steps"],
            checks=[],
            group="utility",
        )
    if r.get("stop"):
        c = Cell(
            r["kind"],
            r["params"],
            v,
            r["loads"],
            wear=r.get("wear", 0),
            pose=r.get("pose", (0, 0, 0, 0)),
        )
        d = c.d
        r["parked"] = [
            0,
            *d.qpos[:15].tolist(),
            *([0] * 9),
            *d.qpos[15:].tolist(),
            *([0] * 11),
            *d.ctrl[1:].tolist(),
            *d.act.tolist(),
            *d.actuator_force[1:].tolist(),
            *r["stop"]["plate"],
            r["stop"]["quaternion"][3],
        ]
        r["snapshot"] = "park-" + s.c3.sha(wire([v, r["kind"], r["params"], r["fit"]]))
        models[r["snapshot"]] = export_model(c.m, True)
    for o in r["operations"]:
        tr = o["track"]
        f = bank[tr]
        o["columns"] = f.shape[1]
        traces[tr] = b64encode(
            gzip.compress(
                f.astype("<f4", copy=False).tobytes(), compresslevel=7, mtime=0
            )
        ).decode()
        if "task" in o:
            key = v + "-" + o["task"]
            models[key] = geometry(tools(o["task"], v, o["shift_mm"])[0])
        else:
            p = r["fixtures"][o["vessel"]] if "fixtures" in r else r["params"]
            fault = r.get("fault", "")
            fit = Fit(**o.get("fit", r.get("fit", {})))
            key = s.c3.sha(wire([old, v, o["kind"], p["slot"], fault, vars(fit)]))
            if key not in models:
                if old:
                    m = cell_model(
                        o["kind"],
                        tuple(p["slot"]),
                        tuple(p["xy"]),
                        v,
                        fault if fault in ("narrow", "tight") else None,
                        fault == "jam",
                        fault == "unlocked",
                        fit,
                    )
                else:
                    m = make(o["kind"], p, v, fault, fit, o["pole_hz"], o["wear_mm"])
                models[key] = export_model(m, not old)
        o["model"] = key
    room = clip(r, blob) if blob else None
    return dict(models=models, tracks=traces, trial=r if not room else None, room=room)


def load_case(code):
    phase, v, label, index = code.split("/")
    folder = directory(phase, v, label)
    r = records(phase, v, label)[int(index)]
    bank = select_tracks(folder, [r] if label == "utility" else r["operations"])
    blob = (folder / (r["scene"] + ".npz")).read_bytes() if label == "trials" else None
    return package(r, bank, phase, v, blob)


def catalog(phases=PHASES):
    data = []
    for phase in phases:
        for v in previous.VARIANTS:
            for label in GROUPS:
                if phase == "v5" and label not in ("trials", "probes", "utility"):
                    continue
                folder = directory(phase, v, label)
                if phase != "v5" and not (folder / "manifest.json").is_file():
                    continue
                rows = records(phase, v, label)
                for i, r in enumerate(rows):
                    if label == "trials" and r["seed"] != rows[0]["seed"]:
                        continue
                    entry = {
                        k: r[k]
                        for k in (
                            "kind",
                            "seed",
                            "scene",
                            "zone",
                            "loads",
                            "fault",
                            "fit_name",
                            "delay_ms",
                            "hz",
                            "pose",
                            "slip",
                            "channel",
                            "wear",
                            "task",
                            "shift_mm",
                            "status",
                            "raw",
                            "expect",
                        )
                        if k in r
                    }
                    code = f"{phase}/{v}/{label}/{i}"
                    entry.update(
                        id=code,
                        version=phase,
                        v=v,
                        label=label,
                        group=r.get("group", label),
                        error=bool(r.get("checks")),
                    )
                    if label == "utility":
                        entry["outcome"] = r["reason"]
                    elif r.get("stop"):
                        entry["outcome"] = r["stop"]["reason"]
                    else:
                        entry["outcome"] = (
                            r.get("status") or r["operations"][-1]["reason"]
                        )
                    data.append(entry)
    return data


def offline(x):
    k = x["label"]
    if k == "probes":
        return (
            x["group"] == "paired"
            and x["zone"] == "middle"
            and x["fault"] in ("normal", "load", "miss", "jam")
            and int(x["id"].split("/")[-1]) < 30
            and (
                x["version"] != "independent"
                or x["fault"] != "load"
                or x["loads"][0] == 13
            )
        )
    if k == "trials":
        return x["scene"] == "normal" and x["version"] == "public"
    if k == "utility":
        return x["shift_mm"] == 0 and x["version"] == "public"
    if k == "shift":
        return True
    if k == "drive":
        return x["kind"] == "ep15" and x["loads"] == [13, 67]
    if k == "wear":
        return x["kind"] == "pcr200" and x["loads"] == [13, 67]
    if k == "repeat":
        return x["version"] == "public"
    return k == "aging"


def build(dev=False):
    listing = catalog(("development",) if dev else PHASES)
    if not dev:
        summary = s.c3.load(HERE / "validation/report.json")["summary"]
        results = s.c3.load(HERE / "comparison.json")
    else:
        summary = s.c3.load(HERE / "development/report.json")["summary"]
        results = {}
    for x in listing:
        x["offline"] = offline(x) or dev
    records_data = dict(
        stations=KIT["stations"],
        config=CFG,
        summary=summary,
        results=results,
        items=listing,
    )
    yield "records.js", b"window.PCR06=" + wire(records_data) + b";\n"
    for v in previous.VARIANTS:
        archive = dict(models={}, tracks={}, cases={})
        for x in listing:
            if x["offline"] and x["v"] == v:
                case = load_case(x["id"])
                for key in ("models", "tracks"):
                    archive[key].update(case.pop(key))
                archive["cases"][x["id"]] = case
        yield v + ".js", b"window.localRuns=" + wire(archive) + b";\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--development", action="store_true")
    args = parser.parse_args()
    for name, payload in build(args.development):
        print(name, len(payload))
        if args.check:
            if (HERE / name).read_bytes() != payload:
                raise ValueError(name)
        else:
            (HERE / name).write_bytes(payload)
