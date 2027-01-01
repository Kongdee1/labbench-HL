"""Static counterfactual poses on a separate model, never used to advance a run."""

from itertools import product
import json
import mujoco as mj
from ..v3.traffic import OUTLINE, RESERVE
from .model import INSTRUMENTS, PLATE, SPEC, HOME_ARM, Y, model


def survey():
    m, _ = model(())
    d = mj.MjData(m)

    def pair(a, b):
        return float(mj.mj_geomDistance(m, d, m.geom(a).id, m.geom(b).id, 5.0, None))

    def mm(x):
        return round(x * 1000, 3)

    # At full reach, the two wrists sweep opposing edges of the X stroke.
    # The most compact layouts are for detecting interference, not legal routes.
    sides = ["boom", "hand", "left", "right", "wrist"]
    poses = []
    for pitch in (SPEC["pitch_mm"], 1400, 1300, 1250, 1200, 1100, 1050, 1000):
        d.qpos[:14] = [0, 0, *HOME_ARM, pitch / 1000, 0, *HOME_ARM]
        d.qpos[[2, 9]] = [0.23, -0.805]
        d.qpos[[3, 10]] = Y
        mj.mj_forward(m, d)
        distance, a, b = min(
            (pair(a + "0", b + "1"), a, b) for a, b in product(sides, repeat=2)
        )
        envelope = pitch - mm(OUTLINE[2] - OUTLINE[0])
        poses.append(
            dict(
                pitch_mm=pitch,
                envelope_mm=envelope,
                arms_mm=mm(distance),
                pair=[a, b],
                rail_mm=mm(pair("rail0", "rail1")),
                admissible=envelope >= mm(RESERVE),
            )
        )
    # Also check the crossing under the vehicle's own rail, not just tool-to-tool.
    d.qpos[[2, 3]] = 0
    mj.mj_forward(m, d)
    headroom = mm(pair("boom0", "rail0"))
    old = headroom - (SPEC["rail_center_z_mm"] - 1385)
    d.qpos[2] = -0.28
    mj.mj_forward(m, d)
    mast = mm(pair("boom0", "mast0"))
    grip = json.loads(INSTRUMENTS.read_text())[SPEC["gripper_reference"]]["spec"]
    return dict(
        poses=poses,
        old_rail_mm=old,
        rail_mm=headroom,
        mast_mm=mast,
        box_long_mm=PLATE["length"],
        stroke_mm=grip["stroke"],
        model_open_mm=SPEC["jaw_gap_mm"],
        boss_mm=SPEC["case"]["grip_width_mm"],
        reach_mm=mm(m.actuator_ctrlrange[3, 1]),
        unreachable_mm=750,
        pad_mm=mm(Y),
        x_limit_mm=mm(m.actuator_ctrlrange[0, 1]),
    )
