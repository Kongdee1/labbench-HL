"""Map the complete dry collision assembly to the provisional parts register."""

import csv
import json
import argparse
from experiments.pcr.v4.model import cell_model, VARIANTS, ROOT
from experiments.pcr.v4.utility import TASKS, tools
from scripts.build_pcr03 import geometry

PARTS = ROOT / "library/parts/pcr-v4.csv"
DEST = ROOT / "library/models/pcr-v4"


def part_id(name, variant, scene):
    if name == "palm":
        return "H01"
    if name.startswith(("pad", "toe")):
        return "H02" if name.endswith("L") else "H03"
    if name in ("stem", "beak", "back_rib"):
        return "H04" if variant == "round" else "H05"
    if scene in TASKS:
        return dict(
            top="J03",
            under="J03",
            toe="J03",
            twist="J04",
            ring="J05",
            cover="J06",
            button="J07",
            panel="J08",
        )[scene]
    mapping = {
        "neighbor_": "R02",
        "rack": "R01",
        "socketEnd": "D05",
        "socket": "D03",
        "cheek": "D03",
        "guide": "D01",
        "runner": "D02",
        "spine": "D02",
        "keeper": "D04",
        "gripArm": "D06",
        "stalk": "D06",
        "handle": "D06",
        "rim": "T02",
        "blocker": "J01",
        "railStop": "J02",
        "wall": "T01",
        "cone": "T01",
        "lip": "T01",
        "cap": "T03",
        "tab": "T03",
        "bead": "T03",
    }
    return next(v for k, v in mapping.items() if name.startswith(k))


def build():
    with PARTS.open() as f:
        parts = {row["id"]: row for row in csv.DictReader(f)}
    rows = []
    cad = {}
    for v in VARIANTS:
        for scene in ("ep15", "pcr200", *TASKS):
            m = (
                tools(scene, v)[0]
                if scene in TASKS
                else cell_model(scene, (1, 2), (0, 0), v, blocked=True)
            )
            model = geometry(m)
            for g in model["geoms"]:
                name = g["name"]
                component = part_id(name, v, scene)
                if component not in parts:
                    raise KeyError(component)
                if scene == "ep15" and component.startswith("H"):
                    cad.setdefault(v, []).append(g)
                if (
                    v == "round"
                    and scene not in TASKS
                    and (g["parent"] == "sleeve" or name == "rim")
                ):
                    cad.setdefault(scene, []).append(g)

                def vec(a):
                    return " ".join(f"{x:.9g}" for x in a)

                rows.append(
                    dict(
                        variant=v,
                        scene=scene,
                        part=component,
                        body=g["parent"],
                        shape=name,
                        primitive=g["type"],
                        local_mm=vec(g["pos"]),
                        half_mm=vec(g["size"]),
                        quat_wxyz=vec(g["quat"]),
                    )
                )
    return rows, cad


if __name__ == "__main__":
    import io

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    rows, cad = build()
    text = io.StringIO()
    w = csv.DictWriter(text, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    DEST.mkdir(exist_ok=True)
    for name, content in [
        ("mapping.csv", text.getvalue()),
        ("shapes.json", json.dumps(cad, indent=2) + "\n"),
    ]:
        if check:
            if (DEST / name).read_text() != content:
                raise ValueError(name)
        else:
            (DEST / name).write_text(content)
    print(len(rows), "instances", len({r["part"] for r in rows}), "component IDs")
