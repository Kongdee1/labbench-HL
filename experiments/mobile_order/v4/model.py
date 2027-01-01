"""Single-world fixture assembled from the MO2 arm and MO3 station geometry, in SI units."""

from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import mujoco as mj

from ..v2 import scene
from ..v3.geometry import equipment
from ..v3.traffic import HOME

HERE = Path(__file__).resolve().parent
LIB = HERE.parents[2] / "library"
PARTS = LIB / "parts/v1.json"
ASSEMBLY = LIB / "assemblies/mobile-v4.json"
INSTRUMENTS = LIB / "instruments/v1.json"
SPEC = json.loads(ASSEMBLY.read_text())
PLATE = json.loads(PARTS.read_text())[SPEC["case"]["reference"]]["spec"]
X = tuple(x / 1000 for x in SPEC["stations_mm"])
SIDE = SPEC["side_slot_mm"] / 1000
Y = SPEC["pad_depth_mm"] / 1000
Z = SPEC["pad_height_mm"] / 1000
DT = scene.DT
OPEN = SPEC["jaw_gap_mm"] / 2000
HIGH = 1.045
HOME_ARM = (0.0, 0.0, HIGH, OPEN, OPEN)
COLORS = (".07 .44 .47", ".74 .31 .17", ".26 .36 .58")
SEATS = {f"pad{i}": (x, Y) for i, x in enumerate(X)} | {"spent": (X[1] + SIDE, Y)}
for i, (x, y) in enumerate(HOME):
    SEATS["nest" + str(i)] = (x, y)
    SEATS["side" + str(i)] = (x + SIDE, y)


def part(name, xyz, half, color, mass=None):
    extra = "" if mass is None else f'mass="{mass/1000}"'
    return ET.fromstring(scene.box(name, xyz, half, color, extra=extra))


def fixtures(world):
    for source in equipment()[0]:
        name = source.get("name")
        if name.startswith(("pad", "rack", "waste")):
            continue
        g = deepcopy(source)
        if name in ("floor", "wall"):
            g.set("pos", "2.55 " + " ".join(g.get("pos").split()[1:]))
            g.set("size", "4.30 " + " ".join(g.get("size").split()[1:]))
        world.append(g)
        if (
            name.endswith("D303")
            or name.startswith("panelD303")
            or name in ("reader", "display", "led")
        ):
            b = deepcopy(g)
            b.set("name", name + "B")
            x, y, z = map(float, g.get("pos").split())
            b.set("pos", scene.vector([x + X[3] - X[2], y, z]))
            world.append(b)
    for name, (x, y) in SEATS.items():
        if name.startswith("pad") or name == "spent":
            world.append(
                part(
                    name,
                    (x, y, Z - 0.045),
                    (0.076, 0.093, 0.045),
                    scene.RED if name == "spent" else scene.BLUE,
                )
            )


def cart(template, world, drives, sensors, i):
    suffix = str(i)
    drive = deepcopy(template.find("worldbody/body[@name='drive']"))
    base = drive.find("body")
    for body, vec, ref, limits in (
        (drive, (1, 0, 0), HOME[i][0], "-.12 5.22"),
        (base, (0, 1, 0), HOME[i][1], "-3.22 .05"),
    ):
        body.set("pos", scene.vector([v * ref for v in vec]))
        joint = body.find("joint")
        joint.set("ref", str(ref))
        joint.set("range", limits)
    base.find("geom[@name='rail']").set(
        "pos", f"-.27 -.23 {SPEC['rail_center_z_mm']/1000}"
    )
    base.find("geom[@name='nest']").set("size", ".076 .093 .024")
    base.append(part("side", (SIDE, 0, Z - 0.024), (0.076, 0.093, 0.024), scene.LIGHT))
    for g in drive.iter("geom"):
        g.attrib.pop("class", None)
        if g.get("name") in ("boom", "nest"):
            g.set("rgba", COLORS[i] + " 1")
    for axis in list(template.find("actuator"))[1:]:
        a = deepcopy(axis)
        name = a.get("joint")
        if name in ("drive", "base"):
            a.set("ctrlrange", drive.find(f".//joint[@name='{name}']").get("range"))
        if name == "base":
            # Same planar carriage drive as MO3, now with the full articulated mass.
            a.attrib.update(kp="40000", kv="2200")
        a.attrib.update(joint=name + suffix, name=name + suffix)
        drives.append(a)
        ET.SubElement(sensors, "jointpos", joint=name + suffix)
    for node in drive.iter():
        if node.get("name"):
            node.set("name", node.get("name") + suffix)
    base.set("name", "cart" + suffix)
    world.append(drive)


def payload(world, index, seat, case):
    tag = str(index)
    x, y = SEATS[seat]
    body = ET.SubElement(world, "body", name="load" + tag, pos=f"{x} {y} {Z+.0001}")
    ET.SubElement(body, "freejoint")
    if case:
        spec = SPEC["case"]
        h = spec["base_height_mm"] / 2000
        body.append(
            part(
                "case" + tag,
                (0, 0, h),
                (PLATE["width"] / 2000, PLATE["length"] / 2000, h),
                scene.LIGHT,
                spec["mass_g"],
            )
        )
        hz = spec["grip_height_mm"] / 2000
        body.append(
            part(
                "grip" + tag,
                (0, 0, 2 * h + hz),
                (spec["grip_width_mm"] / 2000, spec["grip_depth_mm"] / 2000, hz),
                scene.BLUE,
                spec["grip_g"],
            )
        )
        label = scene.marker(f"B{index+1:08x}", 0, 0, 2 * h + 2 * hz + 0.0002)
        body.extend(ET.fromstring("<label>" + label + "</label>"))
    else:
        spec = SPEC["sample"]
        hx, hy, hz = (spec[k + "_mm"] / 2000 for k in ("width", "depth", "height"))
        body.append(
            part("grip" + tag, (0, 0, hz), (hx, hy, hz), scene.C, spec["mass_g"])
        )


@lru_cache(maxsize=24)
def model(layout):
    if len({seat for seat, case in layout}) != len(layout):
        raise ValueError("double seat")
    template = ET.fromstring(scene.xml("B00000001", [0, 0, 0], 0, "normal"))
    root = ET.Element("mujoco", model="MO4")
    for k in ("compiler", "option", "visual", "default"):
        root.append(template.find(k))
    world = ET.SubElement(root, "worldbody")
    drives = ET.SubElement(root, "actuator")
    sensors = ET.SubElement(root, "sensor")
    fixtures(world)
    for i in range(3):
        cart(template, world, drives, sensors, i)
    for i, (seat, case) in enumerate(layout):
        payload(world, i, seat, case)
    xml = ET.tostring(root, encoding="unicode")
    return mj.MjModel.from_xml_string(xml), xml
