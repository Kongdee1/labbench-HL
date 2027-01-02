"""Check the parts library and write the human-readable view of lab-v1.

Rules enforced here, so they cannot quietly rot:

- every item carries class, status, basis, interface, verification, simulation;
- a modified standard part (改造件) names the part it came from, what changed,
  why, what that invalidates and what it keeps, and the base must exist;
- simulation is one of ready, geometry-only, none, so a consumer can tell what
  can be modelled today;
- every simulation parameter points at an item that exists and says whether its
  value is measured, from a datasheet, derived from other values, or assumed;
- ids do not collide with the older catalogs;
- every item says which route it serves: A, B or shared;
- every hardware item says which version it is: gantry, arm or shared;
- a dimension that scales with tube size carries both tiers and a scale record,
  and tolerances, which do not scale in the source, are left alone.

    python -m scripts.library_check            # check only
    python -m scripts.library_check --csv      # check, then rewrite the CSV view
"""

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "library"
OLD_PARTS = LIB / "parts" / "v1.json"
OLD_INSTRUMENTS = LIB / "instruments" / "v1.json"
NEW_PARTS = LIB / "parts" / "lab-v1.json"
NEW_INSTRUMENTS = LIB / "instruments" / "lab-v1.json"
HW_PARTS = LIB / "parts" / "hw-v1.json"
HW_INSTRUMENTS = LIB / "instruments" / "hw-v1.json"
SIM = LIB / "parts" / "lab-v1-sim.json"
VIEW = LIB / "parts" / "lab-v1.csv"

CLASSES = {"标准件", "外购件", "自定义件", "改造件", "替身", "工装"}
STATUS = {"provisional", "reviewed"}
SIMULATION = {"ready", "geometry-only", "none"}
SOURCES = {"measured", "datasheet", "derived", "assumed"}
VERSIONS = {"gantry", "arm", "shared"}
# Route A adapts to today's human lab and keeps cap opening; route B is the fully
# automated lab on pierceable seals; "shared" is used by both or belongs to neither.
ROUTES = {"A", "B", "shared"}
# "derived" means computed here from other library values or from first principles;
# the note must say how, so the number can be recomputed when its inputs change.
REQUIRED = ("name", "class", "line", "route", "status", "basis", "interface",
            "verification", "simulation")
MODIFICATION = ("base", "base_file", "changed", "reason", "invalidates", "keeps")
COLUMNS = ["编号", "名称", "类别", "线", "路线", "版本", "改自", "状态", "仿真", "接口", "定型前核对"]


def load():
    return {
        "old_parts": json.loads(OLD_PARTS.read_text()),
        "old_instruments": json.loads(OLD_INSTRUMENTS.read_text()),
        "parts": json.loads(NEW_PARTS.read_text()),
        "instruments": json.loads(NEW_INSTRUMENTS.read_text()),
        "hw_parts": json.loads(HW_PARTS.read_text()),
        "hw_instruments": json.loads(HW_INSTRUMENTS.read_text()),
        "sim": json.loads(SIM.read_text()),
    }


def items(data):
    return {
        **data["parts"]["items"],
        **data["instruments"]["items"],
        **data["hw_parts"]["items"],
        **data["hw_instruments"]["items"],
    }


def hardware(data):
    """The two hardware versions. Each of their items must say which version it belongs to."""
    return {**data["hw_parts"]["items"], **data["hw_instruments"]["items"]}


def known(data):
    return set(items(data)) | set(data["old_parts"]) | set(data["old_instruments"])


def problems(data=None):
    """Return every problem as one line. An empty list means the library checks out."""
    data = data or load()
    found = []
    new = items(data)
    old = set(data["old_parts"]) | set(data["old_instruments"])
    for key in sorted(set(new) & old):
        found.append(f"{key}: id already used in the v1 catalogs")
    for key, item in sorted(new.items()):
        for field in REQUIRED:
            if not item.get(field):
                found.append(f"{key}: missing {field}")
        if item.get("class") not in CLASSES:
            found.append(f"{key}: class {item.get('class')!r} is not one of {sorted(CLASSES)}")
        if item.get("status") not in STATUS:
            found.append(f"{key}: status {item.get('status')!r}")
        if item.get("route") not in ROUTES:
            found.append(f"{key}: route {item.get('route')!r} is not one of {sorted(ROUTES)}")
        if item.get("simulation") not in SIMULATION:
            found.append(f"{key}: simulation {item.get('simulation')!r}")
        if item.get("class") == "改造件":
            mod = item.get("modification")
            if not mod:
                found.append(f"{key}: 改造件 without a modification record")
                continue
            for field in MODIFICATION:
                if not mod.get(field):
                    found.append(f"{key}: modification missing {field}")
            base = mod.get("base")
            if base and base not in known(data):
                found.append(f"{key}: modification base {base!r} is not in the library")
            if base == key:
                found.append(f"{key}: modification base points at itself")
            if item.get("basis") != "modified":
                found.append(f"{key}: 改造件 should carry basis 'modified'")
        elif item.get("modification"):
            found.append(f"{key}: modification record on a {item['class']}")
    for key, item in sorted(hardware(data).items()):
        scale = item.get("scale")
        if scale:
            for field in ("s", "meaning", "scaled_fields", "not_scaled", "source"):
                if not scale.get(field):
                    found.append(f"{key}: scale record missing {field}")
            for field in scale.get("scaled_fields", []):
                value = item.get("spec", {}).get(field)
                if not isinstance(value, dict) or set(value) != {"s1_ep", "s06_thin"}:
                    found.append(f"{key}: {field} is scaled by s, so give s1_ep and s06_thin")
            for field in scale.get("not_scaled", []):
                if isinstance(item.get("spec", {}).get(field), dict):
                    found.append(f"{key}: {field} is not scaled by s in the source")
        for field, value in sorted(item.get("spec", {}).items()):
            if isinstance(value, dict) and set(value) == {"s1_ep", "s06_thin"} and not scale:
                found.append(f"{key}: {field} gives both tube sizes but the item has no scale record")
        if item.get("version") not in VERSIONS:
            found.append(f"{key}: version {item.get('version')!r} is not one of {sorted(VERSIONS)}")
    for name, row in sorted(data["sim"]["parameters"].items()):
        if row.get("source") not in SOURCES:
            found.append(f"{name}: source {row.get('source')!r}")
        if row.get("part") not in known(data):
            found.append(f"{name}: part {row.get('part')!r} is not in the library")
        if ("value" in row) == ("range" in row):
            found.append(f"{name}: give either value or range")
        span = row.get("range")
        if span is not None and (len(span) != 2 or span[0] >= span[1]):
            found.append(f"{name}: range {span} is not ordered")
        if not row.get("unit"):
            found.append(f"{name}: missing unit")
    return found


def view(data=None):
    data = data or load()
    rows = []
    for key, item in items(data).items():
        mod = item.get("modification") or {}
        rows.append(
            {
                "编号": key,
                "名称": item["name"],
                "类别": item["class"],
                "线": item["line"],
                "路线": item["route"],
                "版本": item.get("version", ""),
                "改自": mod.get("base", ""),
                "状态": item["status"],
                "仿真": item["simulation"],
                "接口": item["interface"],
                "定型前核对": item["verification"],
            }
        )
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", action="store_true", help="rewrite the CSV view")
    args = parser.parse_args(argv)
    data = load()
    found = problems(data)
    for line in found:
        print(line)
    if found:
        return 1
    if args.csv:
        with VIEW.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(view(data))
        print(f"wrote {VIEW}")
    counted = {}
    for item in items(data).values():
        counted[item["class"]] = counted.get(item["class"], 0) + 1
    print("items", len(items(data)), counted)
    return 0


if __name__ == "__main__":
    sys.exit(main())
