"""Island B v2. SI MuJoCo dynamics, Y up. Part drawings and UI use mm."""

from pathlib import Path
import json

import mujoco as mj

HERE = Path(__file__).resolve().parent
LIB = HERE.parents[2] / "library"
CONFIG = json.loads((LIB / "assemblies/island-b-v2.json").read_text())
PARTS = json.loads((LIB / "parts/v1.json").read_text())
RIG = json.loads((LIB / "contact-v2.json").read_text())["assumptions"]
ARM, L, BASE = (CONFIG[k] for k in ("arm", "layout", "carrier"))
SITES = ["I", "A", "B", "C", "O"]


def xyz(values):
    return " ".join(f"{v * .001:.10f}" for v in values)


def box(name, pos, size, extra=""):
    half = xyz(v / 2 for v in size)
    return f'<geom name="{name}" type="box" pos="{xyz(pos)}" size="{half}" {extra}/>'


def cylinder(name, x, bottom, z, radius, height):
    return (
        f'<geom name="{name}" type="cylinder" pos="{xyz([x,bottom+height/2,z])}" '
        f'quat="1 1 0 0" size="{xyz([radius,height/2])}"/>'
    )


def mass(kg, iy, pos=(0, 0, 0)):
    tensor = " ".join(map(str, iy))
    return f'<inertial mass="{kg}" pos="{xyz(pos)}" diaginertia="{tensor}"/>'


def slot(side, index):
    return [(-1 if side == "I" else 1) * (L["windowX"] + L["drawerTravel"]), L["slotZ"][index - 1]]


def payload(order):
    key = order["id"]
    x, z = slot("I", order["f"])
    h, r = (PARTS[key]["spec"][n] for n in ("height", "diameter"))
    r /= 2
    weight = RIG["bottleKg"][key] + order["dose"] * 0.001
    inertia = weight * (3 * r * r + h * h) / 12e6
    axial = weight * r * r / 2e6
    xml = [
        f'<body name="carrier" pos="{xyz([x,L["deckY"],z])}"><freejoint/>',
        mass(BASE["massKg"], BASE["inertia"], [0, 14, 0]),
    ]
    for name, *v in BASE["boxes"]:
        xml.append(box(name, v[:3], v[3:]))
    sleeve = BASE["sleeve"]
    for axis in (0, 2):
        for sign in (-1, 1):
            pos = [0, sleeve["bottom"] + sleeve["height"] / 2, 0]
            size = [sleeve["span"], sleeve["height"], sleeve["span"]]
            size[axis] = sleeve["thickness"]
            pos[axis] = sign * (r + sleeve["radialGap"] + size[axis] / 2)
            xml.append(box(f"insert{axis}_{sign}", pos, size))
    # Bottle origin is the base. Its inertia follows v1 grip.py, filled mass upper bound.
    xml.extend(
        [
            "</body>",
            f'<body name="bottle" pos="{xyz([x,L["deckY"]+8,z])}"><freejoint/>',
            mass(weight, [inertia, axial, inertia], [0, h * 0.43, 0]),
            cylinder("glass", 0, 0, 0, r, h * 0.68),
            cylinder("neck", 0, h * 0.68, 0, 22.5, h * 0.32),
            "</body>",
        ]
    )
    return "".join(xml)


def build(order, mu, dt, obstacle=False):
    motors = []

    def axis(name, kind, direction, bounds, motor):
        kp, kv, limit = CONFIG["controller"][motor]
        motors.append(
            f'<position name="{name}" joint="{name}" kp="{kp}" kv="{kv}" '
            f'forcelimited="true" forcerange="{-limit} {limit}"/>'
        )
        return (
            f'<joint type="{kind}" name="{name}" axis="{direction}" '
            f'range="{bounds[0]} {bounds[1]}" limited="true"/>'
        )

    def rot(name, index):
        return axis(name, "hinge", "0 -1 0", ARM["jointRanges"][index], name)

    a, b = ARM["L1"], ARM["L2"]
    xml = [
        f"""<mujoco>
      <compiler angle="radian" inertiafromgeom="false"/>
      <option timestep="{dt}" gravity="0 -9.81 0" integrator="implicitfast"
              cone="elliptic" impratio="5" iterations="30" tolerance="1e-9"/>
      <default>
        <geom solref=".004 1" solimp=".93 .98 .0005" condim="3" friction="{RIG["friction"]} .002 .0001"/>
      </default><worldbody>""",
        box("deck", [0, -10, -145], [1584, 20, 1122]),
        cylinder("mast", 0, 0, 0, 90, 466),
    ]
    for ob in L["obstacles"]:
        xml.append(box(ob["name"], ob["center"], ob["size"]))
    xml.extend(
        [box("B.connector", L["connector"][:3], L["connector"][3:]), cylinder("B.nozzle", *L["nozzle"])]
    )
    if obstacle:
        xml.append(box("obstruction", L["probe"][:3], L["probe"][3:]))
    for seat in "ABC":
        x, z = L[seat]
        w, h, d = L["trackSize"]
        span = 0 if seat == "A" else L["nestTravel"]
        xml.append(box("track" + seat, [x, h / 2, z - span / 2], [w, h, d + span]))
    # Mountings at the parent joint are the only excluded adjacent arm bodies.
    # The wrist's hinge and Y slide are in one body. Link angles are relative.
    xml.extend(
        [
            '<body name="link1" pos="0 .495 0" gravcomp="1">',
            rot("shoulder", 0),
            mass(2.4, [0.009, 0.034, 0.034], [a * 0.48, 0, 0]),
            box("upper", [a / 2, 0, 0], [a, 56, 130]),
            cylinder("hub", 0, -28, 0, 65, 56),
            cylinder("pivot", a, -28, 0, 51, 67),
            f'<body name="link2" pos="{xyz([a,70,0])}" gravcomp="1">',
            rot("elbow", 1),
            mass(1.7, [0.006, 0.021, 0.021], [b * 0.5, 0, 0]),
            box("forearm", [b / 2, 0, 0], [b, 52, 104]),
            cylinder("elbowCap", 0, -26, 0, 52, 98),
            cylinder("guide", b, -47, 0, 43, 104),
            f'<body name="tool" pos="{xyz([b,-565,0])}" gravcomp="1">',
            rot("wrist", 2),
            axis("vertical", "slide", "0 1 0", [ARM["minY"] / 1000, ARM["maxY"] / 1000], "vertical"),
            mass(1.1, [0.046, 0.004, 0.047], [0, 185, 0]),
            cylinder("quill", 0, 70, 0, 21, 495),
            box("palm", BASE["palm"][:3], BASE["palm"][3:]),
        ]
    )
    for name, sign in [("L", -1), ("R", 1)]:
        xml.extend(
            [
                f'<body name="finger{name}" gravcomp="1">',
                axis(name, "slide", f"{sign} 0 0", [0.060, 0.091], "finger"),
                mass(0.11, [0.00039, 0.00004, 0.00036], [sign * 3, -68, 0]),
            ]
        )
        for part, x, y, z, *size in BASE["fingers"]:
            xml.append(
                box(part + name, [sign * x, y, z], size, f'priority="1" friction="{mu} .002 .0001"')
            )
        xml.append("</body>")
    xml.append("</body></body></body>")
    for seat, sign in [("I", 1), ("O", -1)]:
        x = slot(seat, 1)[0]
        xml.extend(
            [
                f'<body name="seat{seat}" pos="{xyz([x,0,0])}">',
                axis(seat, "slide", f"{sign} 0 0", [-0.001, 0.191], "slide"),
                mass(3.2, [0.14, 0.16, 0.02]),
                box(seat, [0, 10.5, 0], [138, 7, 644]),
            ]
        )
        if seat == "I":
            # Other capped bottles are secured to the moving drawer. Contact
            # shells included. Mass included in drawer inertia, not free inventory.
            for i, z in enumerate(L["slotZ"], 1):
                if i != order["f"]:
                    xml.append(cylinder(f"neighbor{i}", 0, L["deckY"], z, 35, 148))
        xml.append("</body>")
    for seat in "ABC":
        x, z = L[seat]
        if seat != "A":
            xml.extend(
                [
                    f'<body name="seat{seat}">',
                    axis(seat, "slide", "0 0 -1", [-0.001, 0.178], "slide"),
                    mass(0.52, [0.001, 0.002, 0.001], [x, 10, z]),
                ]
            )
        xml.append(box(seat, [x, 10.5, z], L["nestSize"]))
        if seat != "A":
            xml.append("</body>")
    xml.extend([payload(order), "</worldbody><actuator>", *motors, "</actuator></mujoco>"])
    return mj.MjModel.from_xml_string("".join(xml))
