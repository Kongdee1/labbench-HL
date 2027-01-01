"""Friction-only GL45 neck grip on a linear test stand, independent of the island planner.

Usage: run grip.py with Python and MuJoCo. Dimensions in model() are SI; Y points
up. Only the gripper has actuators. No external forces or kinematic pose writes
are used to hold or move the free bottle. Commands continue after a failed grip
to expose loss in this simulation; they are not a hardware control policy.
"""

import hashlib
import json
import math
from pathlib import Path
import platform

import mujoco as mj
import numpy as np

HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parents[2] / "library"
PARTS = LIBRARY / "parts/v1.json"
CONTACT = LIBRARY / "contact-v2.json"
BOTTLES = json.loads(PARTS.read_text())
ASSUMED = json.loads(CONTACT.read_text())["assumptions"]
LIMIT_N = 18
OPEN_MM, CLOSED_MM = 74, 43
LIFT_MM, FEED_MM = 200, 250
GRIP_BELOW_TOP_MM = 14
# End time (s) and target carriage lift, travel, pad clearance (mm).
COMMANDS = [
    (0.2, 0, 0, OPEN_MM),
    (0.7, 0, 0, CLOSED_MM),
    (0.9, 0, 0, CLOSED_MM),
    (2.5, LIFT_MM, 0, CLOSED_MM),
    (4.0, LIFT_MM, FEED_MM, CLOSED_MM),
    (5.6, 0, FEED_MM, CLOSED_MM),
    (5.8, 0, FEED_MM, CLOSED_MM),
    (6.3, 0, FEED_MM, OPEN_MM),
    (6.8, 0, FEED_MM, OPEN_MM),
]


def model(key, mu, dt):
    spec = BOTTLES[key]["spec"]
    radius, height = spec["diameter"] / 2000, spec["height"] / 1000
    mass = ASSUMED["bottleKg"][key]
    # V3 mass distribution, cylindrical body and smooth neck. Threads and cap omitted.
    transverse = mass * (3 * radius**2 + height**2) / 12
    axial = mass * radius**2 / 2
    fingers = ""
    actuators = ""
    for side, sign in (("left", -1), ("right", 1)):
        x = sign * (OPEN_MM + 8) / 2000
        fingers += f"""
        <body pos="{x} 0 0" gravcomp="1">
          <joint name="{side}" type="slide" axis="{sign} 0 0"/>
          <geom name="{side}" type="box" size=".004 .006 .012" mass=".045"
                priority="1" friction="{mu} .002 .0001"/>
        </body>"""
        actuators += f"""
        <position joint="{side}" kp="50000" kv="90" forcelimited="true"
                  forcerange="{-LIMIT_N} {LIMIT_N}"/>"""

    return mj.MjModel.from_xml_string(f"""
    <mujoco>
      <option timestep="{dt}" gravity="0 -9.81 0" integrator="implicitfast"
              cone="elliptic" impratio="5" iterations="30" tolerance="1e-9"/>
      <default>
        <geom solref=".004 1" solimp=".93 .98 .0005" condim="3"
              friction="{ASSUMED["friction"]} .002 .0001"/>
      </default>
      <worldbody>
        <geom name="table" type="box" pos="0 -.02 .125" size=".8 .02 1"/>
        <body name="stage" gravcomp="1" pos="0 {height-GRIP_BELOW_TOP_MM/1000} 0">
          <inertial mass="1" pos="0 0 0" diaginertia=".002 .002 .002"/>
          <joint name="lift" type="slide" axis="0 1 0"/>
          <joint name="feed" type="slide" axis="0 0 1"/>
          {fingers}
        </body>
        <body name="bottle">
          <freejoint/>
          <inertial mass="{mass}" pos="0 {height*.43} 0"
                    diaginertia="{transverse} {axial} {transverse}"/>
          <geom name="base" type="cylinder" quat="1 1 0 0"
                pos="0 {height*.34} 0" size="{radius} {height*.34}"/>
          <geom name="neck" type="cylinder" quat="1 1 0 0"
                pos="0 {height*.84} 0" size=".022 {height*.16}"/>
        </body>
      </worldbody>
      <actuator>
        <position joint="lift" kp="120000" kv="650" forcelimited="true" forcerange="-100 100"/>
        <position joint="feed" kp="120000" kv="650" forcelimited="true" forcerange="-100 100"/>
        {actuators}
      </actuator>
    </mujoco>""")


def trajectory(dt):
    """Rest-to-rest quintic interpolation. Pad command is per side."""
    for (start, *a), (end, *b) in zip(COMMANDS, COMMANDS[1:]):
        n = round((end - start) / dt)
        u = np.arange(n)[:, None] / n
        mm = np.asarray(a) + (np.asarray(b) - a) * u**3 * (10 - 15 * u + 6 * u**2)
        closing = (mm[:, 2] - OPEN_MM) / 2
        yield start, end, np.column_stack([mm[:, :2], closing, closing]) * 0.001


def run(key, mu, dt):
    m = model(key, mu, dt)
    d = mj.MjData(m)
    body = m.body("bottle").id
    pads = {m.geom("left").id, m.geom("right").id}
    neck, base, table = (m.geom(name).id for name in ("neck", "base", "table"))
    peak_tilt = peak_error = peak_drive = 0.0
    min_lift = min_force = math.inf
    wrench = np.zeros(6)
    max_lift = peak_transit_tilt = 0.0
    lost = None
    seated = True
    # Hold open jaws for the first 0.2 s, letting the bottle settle under gravity.
    segments = [
        (0.0, COMMANDS[0][0], np.zeros((round(COMMANDS[0][0] / dt), 4))),
        *trajectory(dt),
    ]
    for start, _, commands in segments:
        transit = start == COMMANDS[3][0]
        for k, ctrl in enumerate(commands):
            d.ctrl[:] = ctrl
            mj.mj_step(m, d)
            # Body poses and contacts from mj_step refer to this step's initial state.
            x, y, z = d.xpos[body] * 1000
            angle = math.degrees(math.acos(np.clip(d.xmat[body, 4], -1, 1)))
            peak_tilt = max(peak_tilt, angle)
            max_lift = max(max_lift, y)
            peak_drive = max(peak_drive, *abs(d.actuator_force[2:]))
            settle = round((COMMANDS[-1][0] - start) / dt) - k <= round(0.2 / dt)
            if not (transit or settle):
                continue
            touches = set()
            normal = dict.fromkeys(pads, 0.0)
            for index, c in enumerate(d.contact):
                if c.efc_address < 0:
                    continue
                mj.mj_contactForce(m, d, index, wrench)
                if wrench[0] <= 0:
                    continue
                pair = frozenset((c.geom1, c.geom2))
                touches.add(pair)
                if neck in pair:
                    for pad in pair & pads:
                        normal[pad] += wrench[0]
            if transit:
                min_lift = min(min_lift, y)
                peak_transit_tilt = max(peak_transit_tilt, angle)
                min_force = min(min_force, *normal.values())
                if lost is None and min_force <= 0:
                    lost = round(start + k * dt, 5)
            if settle:
                seated &= frozenset((table, base)) in touches and not any(
                    pads & pair for pair in touches
                )
                peak_error = max(peak_error, math.hypot(x, z - FEED_MM))
    if np.any(d.warning.number) or peak_drive > LIMIT_N + 1e-8:
        raise RuntimeError("solver warning or actuator saturation bound exceeded")
    failures = []
    if lost is not None:
        failures.append("lostNeckContact")
    if min_lift < LIFT_MM - 5:
        failures.append("lowClearance")
    if peak_transit_tilt > 10:
        failures.append("tilt")
    if not seated:
        failures.append("unsupportedOrHeld")
    if peak_error > 5:
        failures.append("offTarget")
    return dict(
        id=key,
        mu=mu,
        dt=dt,
        massKg=ASSUMED["bottleKg"][key],
        passed=not failures,
        failures=failures,
        minTravelHeightMM=round(min_lift, 4),
        maxLiftMM=round(max_lift, 4),
        firstLostInTravelS=lost,
        minPadNormalInTravelN=round(min_force, 4),
        peakTravelTiltDeg=round(peak_transit_tilt, 4),
        peakTiltDeg=round(peak_tilt, 4),
        peakSettledErrorMM=round(peak_error, 4),
        supportedAndReleased=seated,
        peakFingerDriveN=round(peak_drive, 4),
    )


if __name__ == "__main__":
    metadata = dict(
        status="provisional",
        scope="linear grip bench only; not SCARA path dynamics",
        mujoco=mj.__version__,
        numpy=np.__version__,
        python=platform.python_version(),
        sha256={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__), PARTS, CONTACT]
        },
        randomSeed=None,
        assumptions=[
            "Free bottle with fixed mass, closed-loop actuators, open-loop timed commands, Y up.",
            "Smooth neck cylinder. No cap, threads, real shoulder profile, slosh, or actual supply.",
            "Pad friction varies, table friction remains fixed. Limits apply to drive forces, not peak reactions.",
            "Support requires positive normal force at both pads in each travel sample.",
        ],
        carriageDriveLimitsN=[100, 100],
        peakCommandPerFingerMMs=1.875 * (OPEN_MM - CLOSED_MM) / 2 / 0.5,
        peakCommandLiftMMs=1.875 * LIFT_MM / 1.6,
        peakCommandTravelMMs=1.875 * FEED_MM / 1.5,
        tableFriction=ASSUMED["friction"],
        padSizeMM=[8, 12, 24],
        padLimitN=LIMIT_N,
        neckDiameterMM=44,
        contactBelowTopMM=GRIP_BELOW_TOP_MM,
        commandColumns=["endS", "liftMM", "feedMM", "gapMM"],
        commands=COMMANDS,
        transferSeconds=[2.5, 4.0],
        minTravelHeightMM=LIFT_MM - 5,
        maxTiltDeg=10,
        settleSeconds=[6.6, 6.8],
        maxSettledErrorMM=5,
    )
    cases = [
        run(key, mu, dt)
        for key in ("gl100", "gl250", "gl500")
        for mu in (ASSUMED["friction"], 0.15)
        for dt in (ASSUMED["dt"], ASSUMED["dt"] / 2)
    ]
    (HERE / "grip.json").write_text(
        json.dumps({"meta": metadata, "cases": cases}, indent=2) + "\n"
    )
    for c in cases:
        print(
            c["id"],
            c["mu"],
            c["dt"],
            c["minTravelHeightMM"],
            c["peakTiltDeg"],
            c["peakSettledErrorMM"],
            c["failures"],
        )
