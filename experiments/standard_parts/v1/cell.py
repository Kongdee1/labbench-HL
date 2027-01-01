"""Development adapters only. Run serially in a dedicated process, never in a benchmark."""

from contextlib import contextmanager, ExitStack
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CONFIG = ROOT / "library/assemblies/bench-v1.json"
SPEC = json.loads(CONFIG.read_text())
A, G, TOOLS = (SPEC[k] for k in ("gantry", "gripper", "tools"))
SPEED = np.array([*A["speed_mm_s"], G["finger_mm_s"], G["finger_mm_s"]])
x, y, z = A["travel_mm"]
offset = G["offset_per_side_mm"] * 2
margin = G["gap_margin_mm"]
LOW = np.array([-x / 2, -y / 2, A["min_z_mm"], offset + margin])
HIGH = np.array([x / 2, y / 2, z, offset + G["stroke_mm"] - margin])


def check():
    if (
        SPEC["simulation_only"] is not True
        or not np.isfinite(SPEED).all()
        or min(SPEED) <= 0
        or SPEED[2] > A["max_z_mm_s"]
        or SPEED[3] > G["max_finger_mm_s"]
        or not np.all(LOW < HIGH)
        or margin < 0
        or offset < 0
        or not 0 < G["finger_g"] <= G["max_finger_g"]
        or not 0 < G["length_mm"] <= G["max_length_mm"]
        or TOOLS["pin"]["length_mm"] != G["length_mm"]
    ):
        raise ValueError("incompatible bench")
    for tool in SPEC["routes"].values():
        if tool not in TOOLS:
            raise ValueError(tool)


def mm(*values):
    return " ".join(str(float(v) / 1000) for v in values)


def restrict(xml):
    for i, name in enumerate(("x", "y", "z", "left", "right")):
        lo, hi = (LOW[i], HIGH[i]) if i < 3 else (LOW[3] / 2, HIGH[3] / 2)
        joint = xml.find(f".//joint[@name='{name}']")
        drive = xml.find(f"actuator/position[@joint='{name}']")
        for node, key in ((joint, "range"), (drive, "ctrlrange")):
            limits = node.get(key)
            if limits is None:
                default = xml.find(".//default[@class='jaw']")
                limits = default.find(node.tag).get(key)
            a, b = map(float, limits.split())
            node.set(key, f"{max(lo/1000,a)} {min(hi/1000,b)}")


def flat(source):
    xml = ET.fromstring(source)
    h = G["length_mm"]
    thick, width = TOOLS["flat"]["section_mm"]
    a, b, c = G["size_mm"]
    palm = xml.find(".//geom[@name='palm']")
    palm.attrib.update(
        size=mm(a / 2, b / 2, c / 2),
        pos=mm(0, 0, h + c / 2),
        mass=str(G["mass_g"] / 1000),
    )
    tool = xml.find(".//geom[@name='palm']/..")
    for trim in tool.findall("geom"):
        if trim.get("class") == "paint":
            trim.set("pos", mm(0, 0, h + c + 88))
        elif trim.get("class") == "trim":
            trim.set(
                "pos",
                mm(0, 0, h + c + 82)
                if trim.get("material") == "alloy"
                else mm(0, -b / 2 - 1, h + c / 2),
            )
    for name, sign in (("left", -1), ("right", 1)):
        finger = tool.find(f"body[@name='{name}']")
        finger.set("pos", mm(sign * (35 + thick / 2), 0, 0))
        finger.find("geom").attrib.update(
            size=mm(thick / 2, width / 2, h / 2),
            pos=mm(0, 0, h / 2),
            mass=str(G["finger_g"] / 1000),
        )
    restrict(xml)
    return ET.tostring(xml, encoding="unicode")


@contextmanager
def development():
    """Swap only equipment. All terminal conditions, force limits and scoring stay local to each task."""
    from labbench import scene, sim
    from experiments.contact.v2 import fixtures
    from experiments.contact.v3 import model
    from experiments.dry_handoff.v1 import physics, trial

    check()
    with TemporaryDirectory() as tmp, ExitStack() as stack:

        def bind(module, name, value):
            stack.enter_context(patch.object(module, name, value))

        path = Path(tmp) / "workcell.xml"
        path.write_text(flat(scene.ROOT.joinpath(path.name).read_text()))
        for module in (scene, fixtures):
            bind(module, "ROOT", path.parent)
        bind(sim, "SPEED", np.minimum(sim.SPEED, SPEED / 1000))
        original = physics.xml
        bind(physics, "xml", lambda s: flat(original(s)))
        for module in (physics, trial):
            bind(module, "LOW", np.maximum(module.LOW, LOW / 1000))
            bind(module, "HIGH", np.minimum(module.HIGH, HIGH / 1000))
        bind(
            physics,
            "SPEED",
            np.minimum(physics.SPEED, np.r_[SPEED[:3], 2 * SPEED[3]] / 1000),
        )
        step = TOOLS["step"]
        original_half = model.G["stroke"] / 2
        for data, values in (
            (
                model.G,
                dict(
                    model=G["model"],
                    size=G["size_mm"],
                    mass=G["mass_g"],
                    stroke=G["stroke_mm"],
                    force=G["rated_force_N"],
                    max_finger_speed=G["max_finger_mm_s"],
                    max_finger_length=G["max_length_mm"],
                    max_finger_mass=G["max_finger_g"],
                    friction_payload=G["friction_payload_g"],
                ),
            ),
            (
                model.D,
                dict(
                    speed=np.minimum(model.D["speed"], SPEED).tolist(),
                    finger_length=G["length_mm"],
                    finger_mass=G["finger_g"],
                    pad_height=step["pad_mm"][2],
                    pad_width=step["pad_mm"][1],
                ),
            ),
        ):
            stack.enter_context(patch.dict(data, values))
        machine = model.machine

        def stepped(xml, world, v):
            machine(xml, world, v)
            # The v3 coordinates are physical half gaps. Intersect with v3's original 55 mm limit.
            for side in ("left", "right"):
                xml.find(f".//joint[@name='{side}']").set("range", mm(0, original_half))
                xml.find(f"actuator/position[@joint='{side}']").set(
                    "ctrlrange", mm(0, original_half)
                )
            restrict(xml)

        bind(model, "machine", stepped)
        yield
