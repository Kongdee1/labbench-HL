"""Contact proxies in v1 view coordinates. Convert mm to m once at the XML boundary."""

from pathlib import Path
import json
from xml.etree.ElementTree import Element, SubElement, tostring
import mujoco as mj
import numpy as np

HERE = Path(__file__).resolve().parent
LIB = HERE.parents[2] / "library"
PARTS = json.loads((LIB / "parts/v1.json").read_text())
P = json.loads((LIB / "contact-v2.json").read_text())
R, T, F, H = [PARTS[k]["spec"] for k in ("rack", "tray", "fork", "bridge")]
A = P["assumptions"]
X = [-R["width"], 0, R["width"]]
FRONT, REAR = R["front"], R["rear"]


def Y(f):
    return R["first"] + (f - 1) * R["pitch"]


def vec(v):
    return " ".join(str(float(x)) for x in v)


def mm(v):
    return vec(np.array(v) * 0.001)


# Contact mask: static cabinet, free tray, free bottle, one bit per independent car.
def rig(bottle, drop=0, block=0, dt=0.001):
    spec = PARTS[bottle]["spec"]
    root = Element("mujoco")
    SubElement(root, "compiler", angle="radian", inertiafromgeom="false")
    SubElement(
        root,
        "option",
        gravity="0 -9.81 0",
        timestep=str(dt),
        cone="elliptic",
        integrator="implicitfast",
        iterations="30",
        tolerance="1e-9",
        impratio="5",
    )
    world = SubElement(root, "worldbody")
    actuators = SubElement(root, "actuator")

    def geom(body, name, xyz, size, bit=1, cylinder=False):
        attrs = dict(
            name=name,
            pos=mm(xyz),
            type="cylinder" if cylinder else "box",
            size=mm([size[0], size[1] / 2] if cylinder else np.array(size) / 2),
            contype=str(bit),
            conaffinity=str(63 ^ bit),
            friction=f"{A['friction']} .002 .0001",
            solref=".004 1",
            solimp=".93 .98 .0005",
            condim="3",
        )
        if cylinder:
            attrs["quat"] = "1 1 0 0"
        SubElement(body, "geom", **attrs)

    def body(parent, name, pos, mass, inertia, center=(0, 0, 0), gravity=True):
        b = SubElement(
            parent, "body", name=name, pos=mm(pos), gravcomp="0" if gravity else "1"
        )
        SubElement(
            b, "inertial", pos=mm(center), mass=str(mass), diaginertia=vec(inertia)
        )
        return b

    def motor(b, name, kind, axis, kp, kv, force):
        SubElement(b, "joint", name=name, type=kind, axis=axis)
        SubElement(
            actuators,
            "position",
            joint=name,
            kp=str(kp),
            kv=str(kv),
            forcelimited="true",
            forcerange=vec([-force, force]),
        )

    geom(world, "ground", [0, -15, 0], [7000, 30, 8500])
    for i, x in enumerate(X):
        n = f"L{i+1}"
        for f in range(1, R["levels"] + 1):
            y = Y(f)
            base = f"{n}.F{f}"
            geom(world, base + ".deck", [x, y - 12, REAR], [582, 24, 316])
            geom(world, base + ".back", [x, y + 99, REAR - 145], [576, 198, 10])
            for sign in [-1, 1]:
                geom(
                    world,
                    f"{base}.stop{sign}",
                    [x + 90 * sign, y + 4, REAR],
                    [8, 8, 151],
                )
                if (i, f) in [(0, 1), (2, 3)]:
                    geom(
                        world,
                        f"{base}.gate{sign}",
                        [x + sign * 121, y + 115, REAR],
                        [27, 230, 70],
                    )
                    geom(
                        world,
                        f"{base}.eye{sign}",
                        [x + sign * 103, y + 128, REAR],
                        [12, 32, 33],
                    )
                elif (i, f) == (1, 5):
                    geom(
                        world,
                        f"{base}.rim{sign}",
                        [x + sign * 274, y + 8, REAR],
                        [8, 16, 286],
                    )
                else:
                    geom(
                        world,
                        f"{base}.stock{sign}",
                        [x + sign * 191, y + 100, REAR],
                        [155, 200, 219],
                    )
            if (i, f) in [(0, 1), (2, 3)]:
                geom(world, base + ".lintel", [x, y + 245, REAR], [272, 18, 75])
        for s in [-1, 1]:
            # Rail/slider running faces are an unresolved fit, not rigid stops.
            geom(world, f"{n}.rail{s}", [x + s * 223, 830, 36], [29, 1660, 40])
            geom(world, f"{n}.post{s}", [x + s * 300, 830, -20], [28, 1660, 28])
        geom(world, n + ".beam", [x, 1648, 0], [623, 42, 132])
        geom(world, n + ".floor", [x, 35, -16], [632, 72, 693])
    geom(world, "B.cup", [155, Y(5) + 48, REAR], [21, 60], cylinder=True)
    geom(world, "B.parked", [0, Y(5) + 18 + 214 + 63, REAR], [5, 126], cylinder=True)
    if block == 3:
        geom(world, "C.obstacle", [X[2], Y(3) + 34, REAR + 137], [150, 68, 10])
    for j, f in enumerate(H["levels"]):
        name = ["H12", "H23"][j]
        x = (X[j] + X[j + 1]) / 2
        geom(world, name + ".deck", [x, Y(f) - 11, FRONT], [H["width"], 22, H["width"]])
        geom(world, name + ".bracket", [x, Y(f) - 18, FRONT - 96], [30, 36, 206])
        if block == j + 1:
            geom(world, name + ".obstacle", [x - 85, Y(f) + 34, FRONT], [10, 68, 150])
    for i, x in enumerate(X):
        n = f"L{i+1}"
        bit = 8 << i
        car = body(world, n, [x, 0, FRONT], 5, [0.2, 0.2, 0.2], gravity=False)
        motor(car, n, "slide", "0 1 0", 220000, 1800, 300)
        hub = P["hub"]
        geom(
            car,
            n + ".hub",
            [0, hub["centerY"] - drop, 0],
            [hub["radius"], hub["height"]],
            bit,
            True,
        )
        geom(car, n + ".cross", [0, -40, -32], [446, 31, 100], bit)
        geom(car, n + ".panel", [0, -47, 97], [312, 45, 20], bit)
        for sign in [-1, 1]:
            geom(car, f"{n}.side{sign}", [sign * 124, -44, 0], [36, 44, 200], bit)
        turn = body(car, n + ".turn", [0, 0, 0], 0.2, [0.006] * 3, gravity=False)
        motor(turn, n + ".turn", "hinge", "0 1 0", 650, 7, 12)
        for j in range(P["fork"]["sections"]):
            slide = turn
            if j:
                tag = f"{n}.s{j}"
                slide = body(turn, tag, [0, 0, 0], 0.24, [0.001] * 3, gravity=False)
                motor(slide, tag, "slide", "0 0 1", 20000, 135, A["forceLimitN"])
            for sign in [-1, 1]:
                geom(
                    slide,
                    f"{n}.tine{j}.{sign}",
                    [
                        sign * F["spacing"] / 2,
                        -F["thickness"] / 2 - (3 - j) * P["fork"]["stepDown"],
                        0,
                    ],
                    [F["width"], F["thickness"], F["length"]],
                    bit,
                )
    carrier = body(
        world, "tray", [0, 0, 0], A["trayKg"], [0.00048, 0.00094, 0.00048], [0, 12, 0]
    )
    SubElement(carrier, "freejoint")
    geom(
        carrier,
        "tray.plate",
        [0, (T["height"] + T["foot"]) / 2, 0],
        [T["width"], T["height"] - T["foot"], T["depth"]],
        2,
    )
    foot = P["tray"]["footWidth"]
    for sx in [-1, 1]:
        for sz in [-1, 1]:
            geom(
                carrier,
                f"tray.foot{sx}.{sz}",
                [
                    sx * (T["width"] / 2 - P["tray"]["footInset"]),
                    T["foot"] / 2,
                    sz * (T["depth"] / 2 - P["tray"]["footInset"]),
                ],
                [foot, T["foot"], foot],
                2,
            )
    r, h = spec["diameter"] / 2, spec["height"]
    mass = A["bottleKg"][bottle]
    side = mass * (3 * r * r + h * h) / 12e6
    flask = body(
        world,
        "bottle",
        [0, 0, 0],
        mass,
        [side, mass * r * r / 2e6, side],
        [0, h * 0.43, 0],
    )
    SubElement(flask, "freejoint")
    geom(flask, "bottle.body", [0, h * 0.34, 0], [r, h * 0.68], 4, True)
    geom(flask, "bottle.neck", [0, h * 0.84, 0], [22, h * 0.32], 4, True)
    return mj.MjModel.from_xml_string(tostring(root, encoding="unicode"))
