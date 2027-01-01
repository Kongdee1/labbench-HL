"""GL45 bottle and a free single-bottle carrier on an opposing-hook test stand.

Run grip.py with MuJoCo and NumPy. As in island_v1/grip.py, the timed drives
continue after loss for diagnostic purposes only. The solver moves both loads.
Coordinates use Y up, assembly dimensions are in mm, MuJoCo uses SI.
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
ASSEMBLY = LIBRARY / "assemblies/island-b-v2.json"
BOTTLES = json.loads(PARTS.read_text())
ASSUMED = json.loads(CONTACT.read_text())["assumptions"]
CONFIG = json.loads(ASSEMBLY.read_text())
ARM, CARRIER = CONFIG["arm"], CONFIG["carrier"]
LIMIT_N = ARM["forceLimitPerFingerN"]
OPEN_MM, CLOSED_MM = 2 * ARM["openHalf"], 2 * ARM["closedHalf"]
LIFT_MM, FEED_MM = 200, 250
PLATE_TOP_MM = CARRIER["sleeve"]["bottom"]
SIDES = (("L", -1), ("R", 1))
# Same time profile as island_v1. Gap is now between inner stem faces.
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


def box(name, x, y, z, w, h, d, attributes=""):
    """Full widths in mm to MuJoCo half-extents in m."""
    return (
        f'<geom name="{name}" type="box" pos="{x/1000} {y/1000} {z/1000}" '
        f'size="{w/2000} {h/2000} {d/2000}" {attributes}/>'
    )


def sleeve(diameter):
    liner = CARRIER["sleeve"]
    thick, span, height = liner["thickness"], liner["span"], liner["height"]
    r = diameter / 2 + liner["radialGap"] + thick / 2
    y = liner["bottom"] + height / 2
    parts = []
    for side, sign in SIDES:
        parts.append(box("linerX" + side, sign * r, y, 0, thick, height, span))
        parts.append(box("linerZ" + side, 0, y, sign * r, span, height, thick))
    return "".join(parts)


def model(key, mu, dt):
    spec = BOTTLES[key]["spec"]
    radius, height = spec["diameter"] / 2000, spec["height"] / 1000
    mass = ASSUMED["bottleKg"][key]
    transverse = mass * (3 * radius**2 + height**2) / 12
    axial = mass * radius**2 / 2
    carrier = "".join(box(*piece) for piece in CARRIER["boxes"]) + sleeve(
        spec["diameter"]
    )
    fingers = actuators = ""
    for side, sign in SIDES:
        # Preserve 45 g per lateral axis. The translational slides cannot rotate.
        high_priority = f'priority="1" friction="{mu} .002 .0001"'
        pieces = "".join(
            box(name + side, sign * x, y, z, w, h, d, high_priority)
            for name, x, y, z, w, h, d in CARRIER["fingers"]
        )
        fingers += f"""
        <body name="finger{side}" pos="{sign * OPEN_MM / 2000} 0 0" gravcomp="1">
          <inertial mass=".045" pos="0 -.07 0" diaginertia=".00016 .00002 .00016"/>
          <joint name="{side}" type="slide" axis="{sign} 0 0"/>
          {pieces}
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
        <body name="stage" gravcomp="1" pos="0 {ARM["reference"]/1000} 0">
          <inertial mass="1" pos="0 0 0" diaginertia=".002 .002 .002"/>
          <joint name="lift" type="slide" axis="0 1 0"/>
          <joint name="feed" type="slide" axis="0 0 1"/>
          {box("palm", *CARRIER["palm"])}
          {fingers}
        </body>
        <body name="carrier">
          <freejoint/>
          <inertial mass="{CARRIER["massKg"]}" pos="0 .014 0"
                    diaginertia="{" ".join(map(str, CARRIER["inertia"]))}"/>
          {carrier}
        </body>
        <body name="bottle" pos="0 {PLATE_TOP_MM/1000} 0">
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
    """Rest-to-rest quintic interpolation. Gap command is split between sides."""
    for (start, *a), (end, *b) in zip(COMMANDS, COMMANDS[1:]):
        n = round((end - start) / dt)
        u = np.arange(n)[:, None] / n
        mm = np.asarray(a) + (np.asarray(b) - a) * u**3 * (10 - 15 * u + 6 * u**2)
        closing = (mm[:, 2] - OPEN_MM) / 2
        yield start, end, np.column_stack([mm[:, :2], closing, closing]) * 0.001


def run(key, mu, dt):
    m = model(key, mu, dt)
    d = mj.MjData(m)
    bottle, carrier = (m.body(name).id for name in ("bottle", "carrier"))
    plate, base, table = (m.geom(name).id for name in ("plate", "base", "table"))
    fingers = {
        m.geom(part + side).id: i
        for i, (side, _) in enumerate(SIDES)
        for part in ("toe", "stem")
    }
    tool = set(fingers) | {m.geom("palm").id}
    support_pairs = {
        (m.geom("toe" + side).id, m.geom("lip" + side).id) for side, _ in SIDES
    }
    peak_tilt = peak_error = peak_drive = peak_transit_tilt = max_lift = 0.0
    peak_carrier_tilt = peak_carrier_error = peak_offset = 0.0
    min_lift = min_side = min_toe = min_carrier_lift = math.inf
    toe_steps = np.zeros(2, dtype=int)
    toe_peak = np.zeros(2)
    both_steps = travel_steps = 0
    wrench = np.zeros(6)
    lost = None
    seated = True
    segments = [
        (0.0, COMMANDS[0][0], np.zeros((round(COMMANDS[0][0] / dt), 4))),
        *trajectory(dt),
    ]
    for start, _, commands in segments:
        transit = start == COMMANDS[3][0]
        for k, ctrl in enumerate(commands):
            d.ctrl[:] = ctrl
            mj.mj_step(m, d)
            # Derived poses and contacts from mj_step describe the step's initial state.
            x, y, z = d.xpos[bottle] * 1000
            cx, cy, cz = d.xpos[carrier] * 1000
            y -= PLATE_TOP_MM
            angle = math.degrees(math.acos(np.clip(d.xmat[bottle, 4], -1, 1)))
            peak_tilt = max(peak_tilt, angle)
            max_lift = max(max_lift, y)
            peak_drive = max(peak_drive, *abs(d.actuator_force[2:]))
            relative = d.xmat[carrier].reshape(3, 3).T @ (
                d.xpos[bottle] - d.xpos[carrier]
            )
            peak_offset = max(peak_offset, 1000 * math.hypot(relative[0], relative[2]))
            settle = round((COMMANDS[-1][0] - start) / dt) - k <= round(0.2 / dt)
            if not (transit or settle):
                continue
            contacts = set()
            normal = np.zeros(2)
            upward = np.zeros(2)
            for index, c in enumerate(d.contact):
                if c.efc_address < 0:
                    continue
                mj.mj_contactForce(m, d, index, wrench)
                if wrench[0] <= 0:
                    continue
                a, b = c.geom1, c.geom2
                contacts.add(frozenset((a, b)))
                if b in fingers:
                    a, b, ny = b, a, -c.frame[1]
                else:
                    ny = c.frame[1]
                if a in fingers and m.geom_bodyid[b] == carrier:
                    normal[fingers[a]] += wrench[0]
                    # Only upward normal force under the correct lip counts as
                    # under-hook support. Tangential friction never enters here.
                    if (a, b) in support_pairs and ny > 0:
                        upward[fingers[a]] += ny * wrench[0]
            if transit:
                travel_steps += 1
                toe_steps += upward > 0
                toe_peak = np.maximum(toe_peak, upward)
                both_steps += int(min(upward) > 0)
                min_lift = min(min_lift, y)
                min_carrier_lift = min(min_carrier_lift, cy)
                peak_transit_tilt = max(peak_transit_tilt, angle)
                peak_carrier_tilt = max(
                    peak_carrier_tilt,
                    math.degrees(math.acos(np.clip(d.xmat[carrier, 4], -1, 1))),
                )
                min_side = min(min_side, *normal)
                min_toe = min(min_toe, *upward)
                if lost is None and min_side <= 0:
                    lost = round(start + k * dt, 5)
            if settle:
                seated &= (
                    frozenset((table, plate)) in contacts
                    and frozenset((plate, base)) in contacts
                    and not any(tool & pair for pair in contacts)
                )
                peak_error = max(peak_error, math.hypot(x, z - FEED_MM))
                peak_carrier_error = max(
                    peak_carrier_error, math.hypot(cx, cz - FEED_MM)
                )
    if np.any(d.warning.number) or peak_drive > LIMIT_N + 1e-8:
        raise RuntimeError("solver warning or actuator bound exceeded")
    failures = []
    if lost is not None:
        failures.append("lostCarrierContact")
    if not all(toe_steps):
        failures.append("noToeSupport")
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
        carrierMassKg=CARRIER["massKg"],
        passed=not failures,
        failures=failures,
        minTravelHeightMM=round(min_lift, 4),
        minCarrierTravelHeightMM=round(min_carrier_lift, 4),
        maxLiftMM=round(max_lift, 4),
        firstLostInTravelS=lost,
        minSideNormalInTravelN=round(min_side, 4),
        minHookNormalInTravelN=round(min_toe, 4),
        peakUpwardToeNormalN=np.round(toe_peak, 4).tolist(),
        travelSamples=travel_steps,
        toeSupportSamples=toe_steps.tolist(),
        bilateralToeSamples=both_steps,
        bilateralToeCoverage=round(both_steps / travel_steps, 6),
        peakTravelTiltDeg=round(peak_transit_tilt, 4),
        peakCarrierTravelTiltDeg=round(peak_carrier_tilt, 4),
        peakTiltDeg=round(peak_tilt, 4),
        peakBottleOffsetMM=round(peak_offset, 4),
        peakSettledErrorMM=round(peak_error, 4),
        peakCarrierSettledErrorMM=round(peak_carrier_error, 4),
        supportedAndReleased=seated,
        peakFingerDriveN=round(peak_drive, 4),
    )


if __name__ == "__main__":
    metadata = dict(
        status="provisional",
        scope="linear hook bench only; not SCARA path dynamics",
        mujoco=mj.__version__,
        numpy=np.__version__,
        python=platform.python_version(),
        sha256={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__), PARTS, CONTACT, ASSEMBLY]
        },
        randomSeed=None,
        assumptions=[
            "Free bottle and carrier, closed-loop actuators, open-loop commands, Y up.",
            "Fixed pre-fill masses, smooth cylinders. No cap, threads, real shoulder profile or slosh.",
            "Both stem and toe friction vary. Table, plate and sleeve use the same fixed friction.",
            "The liner is integral with the frame. Inertia is prescribed independently of box overlap.",
            "Both sides need positive summed carrier contact normal at every travel sample.",
            "Each toe must exert upward normal force under its own lip in at least one travel sample.",
            "Toe samples and peaks are ordered left, right. Bilateral samples require simultaneous support.",
            "Bottle lift is relative to the plate top at rest. Position error is measured in XZ.",
            "During settling require bottle on plate, plate on table, tool released.",
            "Drive limits apply to actuators only. Support forces are recorded separately.",
        ],
        carriageDriveLimitsN=[100, 100],
        peakCommandPerFingerMMs=1.875 * (OPEN_MM - CLOSED_MM) / 2 / 0.5,
        peakCommandLiftMMs=1.875 * LIFT_MM / 1.6,
        peakCommandTravelMMs=1.875 * FEED_MM / 1.5,
        tableFriction=ASSUMED["friction"],
        fingerLimitN=LIMIT_N,
        closingSeconds=0.5,
        initialToeGapMM=ARM["takeup"],
        sideHalfOpenMM=ARM["openHalf"],
        sideHalfClosedMM=ARM["closedHalf"],
        carrierComMM=[0, 14, 0],
        carrierInertiaKgM2=CARRIER["inertia"],
        commandColumns=["endS", "liftMM", "feedMM", "stemGapMM"],
        commands=COMMANDS,
        transferSeconds=[2.5, 4.0],
        minTravelHeightMM=LIFT_MM - 5,
        maxTiltDeg=10,
        settleSeconds=[6.6, 6.8],
        maxSettledErrorMM=5,
    )
    cases = [
        run(key, mu, dt)
        for key in CONFIG["bottleIds"]
        for mu in (ASSUMED["friction"], 0.15)
        for dt in (ASSUMED["dt"], ASSUMED["dt"] / 2)
    ]
    (HERE / "grip.json").write_text(
        json.dumps({"meta": metadata, "cases": cases}, indent=2, allow_nan=False) + "\n"
    )
    for c in cases:
        print(
            c["id"],
            c["mu"],
            c["dt"],
            c["minTravelHeightMM"],
            c["peakTravelTiltDeg"],
            c["peakSettledErrorMM"],
            c["toeSupportSamples"],
            c["bilateralToeSamples"],
            c["failures"],
        )
