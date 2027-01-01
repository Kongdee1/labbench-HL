"""MO2 temporary fixtures. SI, Z up. Only visual details use collision-free decoration."""

import numpy as np

DT = 0.002
Y = 0.635
SITES = {"S101": 0.0, "W202": 1.7, "D303": 3.4}
HEAD = [-0.18, -0.315]
TIPS = [-0.44, -0.54]
BIN = [-0.66, -0.76]
C = "0.13 0.23 0.30"
LIGHT = ".83 .87 .89"
BLUE = ".10 .52 .58"
RED = ".76 .23 .12"


def vector(xs):
    return " ".join(str(x) for x in xs)


def box(name, pos, size, color, visual=False, extra=""):
    kind = 'class="paint"' if visual else ""
    return f'<geom name="{name}" {kind} pos="{vector(pos)}" size="{vector(size)}" rgba="{color} 1" {extra}/>'


def marker(code, x, y, z, blocked=False):
    # Eight columns by six rows. A type byte, four identifier bytes and a check byte.
    num = int(code[1:], 16 if code[0] == "B" else 10)
    data = bytes([ord(code[0])]) + num.to_bytes(4, "big")
    data += bytes([sum((k + 1) * b for k, b in enumerate(data)) % 251])
    parts = [box("badge" + code, (x, y, z), (0.023, 0.023, 0.0001), "1 .72 .02", True)]
    for row, b in enumerate(data):
        for col in range(8):
            if (b >> (7 - col)) & 1:
                parts.append(
                    box(
                        f"{code}_{row}_{col}",
                        (
                            x + (col - 3.5) * 0.0046,
                            y + (2.5 - row) * 0.0046,
                            z + 0.0002,
                        ),
                        (0.00217, 0.00217, 0.0001),
                        ".015 .022 .028",
                        True,
                    )
                )
    if blocked:
        parts.append(box("cover", (x, y, z + 0.0006), (0.026, 0.025, 0.0002), C, True))
    return "".join(parts)


def decode(image):
    """No model ids or nominal code as input. Find the printed frame by RGB."""
    red, green, blue = image.astype(float).transpose(2, 0, 1)
    y, x = np.where((red > 135) & (green > 85) & (blue < 75) & (red > green * 1.1))
    if len(x) < 250:
        return None
    w, h = np.ptp(x) + 1, np.ptp(y) + 1
    if min(w, h) < 44 or abs(w - h) > 3:
        return None
    cx, cy = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
    raw = []
    for row in range(6):
        b = 0
        for col in range(8):
            i, j = (
                int(round(cy + (row - 2.5) * h / 10)),
                int(round(cx + (col - 3.5) * w / 10)),
            )
            b = b * 2 + int(np.median(red[i - 1 : i + 2, j - 1 : j + 2]) < 90)
        raw.append(b)
    prefix = chr(raw[0])
    if (
        prefix not in ("S", "W", "D", "B")
        or raw[5] != sum((i + 1) * v for i, v in enumerate(raw[:5])) % 251
    ):
        return None
    n = int.from_bytes(bytes(raw[1:5]), "big")
    code = prefix + (f"{n:08x}" if prefix == "B" else f"{n:03d}")
    return (
        code,
        float((cx - (image.shape[1] - 1) / 2) * 0.046 / w),
        float(((image.shape[0] - 1) / 2 - cy) * 0.046 / h),
    )


def xml(item, delta, jitter, mode):
    world = [
        box("floor", (1.7, 0, -0.03), (3.4, 2.35, 0.03), ".68 .74 .76"),
        box("wall", (1.7, 1.45, 1.2), (3.4, 0.033, 1.2), LIGHT, True),
    ]
    for i in range(12):
        world.append(
            box(
                f"line{i}",
                (-1.1 + i * 0.5, -0.38, 0.001),
                (0.155, 0.012, 0.001),
                LIGHT,
                True,
            )
        )
    for i, (site, x) in enumerate(SITES.items()):
        x += delta[i]
        world += [
            box("locker" + site, (x - 0.24, 0.81, 0.37), (0.64, 0.305, 0.37), LIGHT),
            box("top" + site, (x - 0.24, 0.81, 0.75), (0.64, 0.325, 0.01), C),
            box(
                "trim" + site, (x - 0.24, 0.493, 0.65), (0.63, 0.01, 0.018), BLUE, True
            ),
        ]
        for n in range(4):
            world.append(
                box(
                    f"panel{site}{n}",
                    (x - 0.71 + n * 0.312, 0.492, 0.33),
                    (0.148, 0.012, 0.24),
                    ".58 .67 .70",
                    True,
                )
            )
        if i == 0:
            for h in range(5):
                world.append(
                    box(
                        f"shelf{h}",
                        (x - 0.42, 1.01, 0.89 + 0.245 * h),
                        (0.32, 0.17, 0.016),
                        C,
                    )
                )
                for k in range(4):
                    world.append(
                        box(
                            f"stock{h}{k}",
                            (x - 0.65 + k * 0.153, 1, 0.98 + 0.245 * h),
                            (0.055, 0.113, 0.073),
                            BLUE if k == h else LIGHT,
                            True,
                        )
                    )
            for s in (-0.76, -0.08):
                world.append(
                    box("side" + str(s), (x + s, 1.01, 1.40), (0.02, 0.18, 0.65), LIGHT)
                )
        if i == 2:
            world.append(box("reader", (x, 0.989, 0.988), (0.34, 0.16, 0.227), LIGHT))
            world.append(
                box("display", (x, 0.825, 1.02), (0.245, 0.006, 0.099), C, True)
            )
            world.append(
                box("led", (x, 0.815, 1.025), (0.17, 0.005, 0.013), BLUE, True)
            )
        world.append(f'<body name="dock{site}" pos="{x} {Y} .805">')
        if i == 2:
            world.append('<joint name="drift" axis="1 0 0" range="-.02 .02"/>')
        world.append(box("pad" + site, (0.055, 0, 0), (0.15, 0.093, 0.045), BLUE))
        world.append(marker(site, 0.133, 0, 0.0452))
        world.append("</body>")
    for i in range(2):
        world.append(
            box(
                f"rack{i}",
                (1.7 + delta[1] + HEAD[i], Y, 0.785),
                (0.044, 0.05, 0.025),
                C,
            )
        )
        world.append(
            f'<body name="tool{i}" pos="{1.7+delta[1]+HEAD[i]} {Y} .8901"><freejoint/>'
        )
        world.append(
            box(
                f"head{i}",
                (0, 0, 0),
                (0.026, 0.024, 0.020),
                BLUE if i == 0 else RED,
                extra='mass=".038"',
            )
        )
        world.append(
            box(f"nose{i}", (0, 0, -0.05), (0.012, 0.012, 0.03), C, extra='mass=".012"')
        )
        world.append("</body>")
        if mode != "missing_tip" or i == 0:
            world.append(
                f'<body name="tip{i}" pos="{1.7+delta[1]+TIPS[i]} {Y} .7801"><freejoint/>'
            )
            world.append(
                box(
                    f"tip{i}",
                    (0, 0, 0),
                    (0.011, 0.011, 0.020),
                    LIGHT,
                    extra='mass=".009"',
                )
            )
            world.append("</body>")
        world.append(
            box(
                f"waste{i}",
                (1.7 + delta[1] + BIN[i], Y, 0.762),
                (0.045, 0.044, 0.002),
                RED,
            )
        )
    label = "B00000000" if mode == "identity" else item
    world += [
        f'<body name="sample" pos="{delta[0]+jitter} {Y} .8701"><freejoint/>',
        box("sample", (0, 0, 0), (0.026, 0.030, 0.020), C, extra='mass=".052"'),
        marker(label, 0, 0, 0.0202, mode == "occluded"),
        "</body>",
    ]
    actuators = [
        '<position joint="drift" kp="50000" kv="410" ctrlrange="-.02 .02" forcerange="-100 100"/>'
    ]

    def axis(name, xyz, low, high, start, mass, kp, kv, limit):
        actuators.append(
            f'<position name="{name}" joint="{name}" kp="{kp}" kv="{kv}" ctrlrange="{low} {high}" forcerange="{-limit} {limit}"/>'
        )
        return f"""<body name="{name}" gravcomp="1" pos="{vector([u*start for u in xyz])}">
        <joint name="{name}" axis="{vector(xyz)}" ref="{start}" range="{low} {high}"/>
        <inertial pos="0 0 0" mass="{mass}" diaginertia=".01 .01 .01"/>"""

    world += [
        axis("drive", (1, 0, 0), -0.12, 3.52, 0, 20, 40000, 2200, 180),
        axis("base", (0, 1, 0), -0.43, 0.05, -0.32, 9, 36000, 1400, 125),
        box("chassis", (0, 0, 0.398), (0.35, 0.30, 0.34), C),
        box("deck", (0, 0, 0.77), (0.374, 0.32, 0.032), LIGHT),
        box("nest", (0, 0, 0.826), (0.095, 0.093, 0.024), BLUE),
        box("mast", (-0.28, -0.23, 1.105), (0.067, 0.065, 0.303), C),
        box("rail", (-0.27, -0.23, 1.385), (0.59, 0.038, 0.049), LIGHT, True),
        '<camera name="front" pos="0 -.285 1.48" xyaxes="1 0 0 0 .61 .79" fovy="65"/>',
        axis("a", (1, 0, 0), -0.805, 0.23, 0, 2, 30000, 635, 90),
        axis("b", (0, 1, 0), -0.03, 0.70, 0, 1, 26000, 440, 70),
        box("boom", (0, -0.36, 1.31), (0.033, 0.41, 0.033), BLUE, True),
        axis("lift", (0, 0, 1), 0.842, 1.115, 1.045, 0.45, 28000, 237, 65),
        box("wrist", (0, -0.046, 0.109), (0.056, 0.012, 0.057), C, True),
        box("hand", (0, -0.031, 0.055), (0.065, 0.012, 0.011), LIGHT, True),
        '<camera name="wristcam" pos="0 0 .120" fovy="34"/>',
    ]
    for name, sign in [("left", -1), ("right", 1)]:
        world.append(axis(name, (sign, 0, 0), 0.019, 0.063, 0.052, 0.04, 2100, 19, 8))
        world.append(
            box(
                name,
                (sign * 0.004, 0, 0.021),
                (0.004, 0.014, 0.021),
                C,
                extra='friction="1.1 .002 .0001"',
            )
        )
        world.append("</body>")
    world.append("</body>" * 5)
    eq = "".join(
        f'<weld name="socket{i}" body1="tool{i}" body2="tip{i}" relpose="0 0 -.1 1 0 0 0" active="false" solref=".005 1"/>'
        for i in range(2)
        if mode != "missing_tip" or i == 0
    )
    return f"""<mujoco model="MO2"><compiler autolimits="true"/>
    <option timestep="{DT}" integrator="implicitfast" cone="elliptic" impratio="100"/>
    <visual><global offwidth="960" offheight="540"/><quality offsamples="2" shadowsize="1024"/>
    <map znear=".001"/><headlight ambient=".63 .63 .63" diffuse=".4 .4 .4" specular="0 0 0"/></visual>
    <default><joint type="slide"/><geom type="box" solref=".005 1" solimp=".98 .995 .001" friction=".85 .001 .00001"/>
    <default class="paint"><geom contype="0" conaffinity="0" mass="0"/></default></default>
    <worldbody><camera name="room" pos="1.7 -5.0 3.65" xyaxes="1 0 0 0 .48 .88" fovy="33"/>
    {''.join(world)}</worldbody><equality>{eq}</equality><actuator>{''.join(actuators)}</actuator></mujoco>"""
