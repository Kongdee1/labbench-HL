"""DH1: SI units, Z up. No policy access to this module. MuJoCo 3.17."""

from dataclasses import dataclass

import mujoco as mj
import numpy as np

DT = 0.001
HOME = np.array([0.0, -0.2, 0.070, 0.070])  # fingertip lower edge and full gap
SPEED = np.array([0.120, 0.120, 0.018, 0.060])
LOW = np.array([-0.25, -0.25, 0.002, 0.002])
HIGH = np.array([0.25, 0.25, 0.202, 0.110])
FOV = np.degrees(2 * np.arctan(np.tan(np.radians(39)) * 9 / np.hypot(16, 9)))
HUES = dict(
    A=".92 .12 .08",
    B=".12 .83 .19",
    C=".58 .16 .85",
    target=".04 .76 .89",
    other=".96 .75 .04",
)


@dataclass
class Scene:
    seed: int
    group: str
    start: str
    seats: dict
    jitter: tuple
    yaw: float
    mass: float
    mu: float
    eye: tuple
    contrast: float
    noise: float
    width_delta: float
    offset: tuple

    @property
    def end(self):
        return "B" if self.start == "A" else "A"


def sample(seed, group, start):
    if group not in (
        "nominal",
        "vision",
        "mechanical",
        "occupied",
        "wrong",
        "bystander",
    ):
        raise ValueError(group)
    rng = np.random.default_rng(seed)

    def delta(radius, n):
        return tuple(rng.uniform(-radius, radius, n))

    seats = {
        str(k): (x + rng.uniform(-0.012, 0.012), rng.uniform(-0.055, 0.055))
        for x, k in zip((-0.145, 0, 0.145), rng.permutation(list("ABC")))
    }
    v, m = group == "vision", group == "mechanical"
    return Scene(
        seed,
        group,
        start,
        seats,
        delta(0.004 if m else 0.002, 2),
        rng.uniform(-1, 1) * np.radians(5 if m else 2),
        rng.uniform(0.012, 0.0185) if m else 0.01406,
        rng.uniform(0.35, 0.75) if m else rng.uniform(0.7, 1.1),
        (
            *delta(0.0018 if v else 0.0003, 2),
            0.600 + rng.uniform(-1, 1) * (0.002 if v else 0.0005),
        ),
        rng.uniform(0.36, 0.72) if v else 1.0,
        4 if v else 1,
        rng.uniform(-0.0003, 0.0003) if m else 0.0,
        delta(0.0005 if m else 0.00015, 3),
    )


def seq(values):
    return " ".join(f"{v:.10f}" for v in values)


def xml(s):
    # Labels are physical, visible decorations. No masks are supplied to a policy.
    deck = ""
    for name, (x, y) in s.seats.items():
        deck += f"""
        <geom name="{name}" pos="{x} {y} .002" size=".035 .040 .002" rgba=".52 .52 .52 1"/>
        <geom class="paint" name="tag{name}" pos="{x} {y+.032} .0041"
              size=".018 .005 .0001" rgba="{HUES[name]} 1"/>"""
    boxes = ""
    names = ["other"] if s.group == "wrong" else ["target"]
    if s.group in ("occupied", "bystander"):
        names.append("other")
    for i, name in enumerate(names):
        x, y = s.seats[("C" if s.group == "bystander" else s.end) if i else s.start]
        if not i:
            x += s.jitter[0]
            y += s.jitter[1]
        half = (0.035 + s.width_delta) / 2
        boxes += f"""
        <body name="{name}" pos="{x} {y} .01415" euler="0 0 {s.yaw}">
          <freejoint/>
          <geom name="{name}" size="{half} .025 .010" mass="{s.mass}"
                rgba=".055 .055 .055 1" friction="{s.mu} .0002 .00001"/>
          <geom class="paint" size=".012 .015 .0001" pos="0 0 .0101"
                rgba="{HUES[name]} 1"/>
        </body>"""
    fingers = ""
    actuators = ""
    for name, sign in [("left", -1), ("right", 1)]:
        fingers += f"""
        <body name="{name}" pos="{sign*.0385} 0 0" gravcomp="1">
          <joint name="{name}" axis="{sign} 0 0" range=".001 .055" ref=".035"/>
          <geom name="{name}" size=".0035 .010 .0275" pos="0 0 .0275"
                mass=".045" rgba=".20 .20 .20 1" friction="{s.mu} .0002 .00001"/>
        </body>"""
        actuators += f"""
        <position joint="{name}" kp="2500" kv="21" ctrlrange=".001 .055" forcerange="-6 6"/>"""
    return f"""<mujoco model="dry-box">
    <compiler angle="radian" autolimits="true"/>
    <option timestep="{DT}" integrator="implicitfast" cone="elliptic" impratio="50"/>
    <visual><global offwidth="960" offheight="540"/>
      <quality shadowsize="1024" offsamples="4"/>
      <headlight ambient=".55 .55 .55" diffuse=".42 .42 .42" specular="0 0 0"/>
    </visual>
    <default>
      <joint type="slide"/>
      <geom type="box" solref=".004 1" solimp=".97 .995 .001" friction=".6 .0002 .00001"/>
      <default class="paint"><geom contype="0" conaffinity="0" mass="0"/></default>
    </default>
    <worldbody>
      <camera name="top" pos="{seq(s.eye)}" fovy="{FOV}"/>
      <camera name="view" pos=".46 -.70 .51" xyaxes=".835 .55 0 -.25 .38 .89" fovy="33"/>
      <geom name="desk" pos="0 0 -.012" size=".43 .30 .012" rgba=".81 .81 .81 1"/>
      <geom class="paint" name="order" pos="-.30 .165 .0001" size=".025 .015 .0001"
            rgba="{HUES[s.end]} 1"/>
      {deck}
      <body name="y" pos="0 -.200 0">
        <joint name="y" axis="0 1 0" ref="-.200" range="-.25 .25"/>
        <geom class="paint" size=".32 .012 .012" pos="0 0 .41" mass="4" rgba=".40 .40 .40 1"/>
        <body name="x">
          <joint name="x" axis="1 0 0" range="-.25 .25"/>
          <geom class="paint" size=".025 .025 .04" pos="0 0 .39" mass="2"/>
          <body name="z" pos="{seq(np.array(s.offset)+[0,0,.070])}" gravcomp="1">
            <joint name="z" axis="0 0 1" range=".002 .202" ref=".070"/>
            <geom name="palm" pos="0 0 .1035" size=".073 .025 .0485" mass="1.2" rgba=".32 .32 .32 1"/>
            <geom class="paint" pos="0 0 .24" size=".012 .012 .088" mass=".125"/>
            {fingers}
          </body>
        </body>
      </body>
      {boxes}
    </worldbody>
    <actuator>
      <position joint="x" kp="20000" kv="530" ctrlrange="-.25 .25" forcerange="-60 60"/>
      <position joint="y" kp="20000" kv="775" ctrlrange="-.25 .25" forcerange="-60 60"/>
      <position joint="z" kp="20000" kv="330" ctrlrange=".002 .202" forcerange="-40 40"/>
      {actuators}
    </actuator>
    </mujoco>"""


def create(scene):
    model = mj.MjModel.from_xml_string(xml(scene))
    data = mj.MjData(model)
    data.ctrl[:] = [*HOME[:3], 0.035, 0.035]
    mj.mj_step(model, data, nstep=250)  # passive seating before photographing
    mj.mj_forward(model, data)
    return model, data


def photo(model, data, scene, end, leg):
    model.geom("order").rgba[:3] = np.fromstring(HUES[end], sep=" ")
    with mj.Renderer(model, height=360, width=640) as renderer:
        renderer.update_scene(data, camera="top")
        raw = renderer.render()
    rng = np.random.default_rng([scene.seed, leg, 303])
    return np.clip(
        128
        + (raw.astype(float) - 128) * scene.contrast
        + rng.normal(0, scene.noise, raw.shape),
        0,
        255,
    ).astype(np.uint8)


def ramp(begin, end, dwell):
    """Synchronized trapezoid with velocity bounded per axis. Return all motor setpoints."""
    if (
        not np.isfinite([*end, dwell]).all()
        or not 0 <= dwell <= 1
        or (end < LOW).any()
        or (end > HIGH).any()
    ):
        raise ValueError("invalid target")
    travel = max(abs(end - begin) / SPEED)
    blend = min(0.12, travel)
    length = travel + blend
    n = max(1, int(np.ceil(length / DT)))
    t = np.minimum(np.arange(1, n + 1) * DT, length)
    frac = (
        (
            t
            - 0.5 * blend
            + np.maximum(blend - t, 0) ** 2 / (2 * blend)
            - np.maximum(t - travel, 0) ** 2 / (2 * blend)
        )
        / travel
        if travel > 0
        else np.ones(n)
    )
    frac = np.concatenate([frac, np.ones(int(np.ceil(dwell / DT)))])
    u = begin + (end - begin) * frac[:, None]
    return np.column_stack((u[:, :3], u[:, 3] * 0.5, u[:, 3] * 0.5))
