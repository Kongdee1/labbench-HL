"""Map the complete dry collision assembly to the provisional parts register."""

import csv
import json
import argparse
from experiments.pcr.v5.model import cell_model, VARIANTS, ROOT
from experiments.pcr.v5.utility import TASKS, tools
from scripts.build_pcr03 import geometry
from scripts.pcr04_parts import part_id as inherited_part

PARTS = ROOT / "library/parts/pcr-v5.csv"
DEST = ROOT / "library/models/pcr-v5"


def part_id(name, variant, scene):
    return "D05" if name.startswith("foot") else inherited_part(name, variant, scene)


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
