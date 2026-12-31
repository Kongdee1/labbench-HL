"""Kinematic cross-check of the JS paths. Dimensions here are mm, MJCF uses m."""

import json
import math
from pathlib import Path
import subprocess

import mujoco
import numpy as np


def metres(*values):
    return " ".join(f"{v / 1000:.10g}" for v in values)


def vessel(xy, bottom, outer, height, bore):
    """Conservative collision guards for a hollow open vessel."""
    x, y = xy
    walls = []
    radius = (outer + bore) / 2
    for i in range(32):
        theta = i * math.pi / 16
        pos = metres(x + radius * math.cos(theta), y + radius * math.sin(theta),
                     bottom + height / 2)
        size = metres((outer - bore) / 2, outer * math.tan(math.pi / 32), height / 2)
        walls.append(f'<geom type="box" pos="{pos}" size="{size}" euler="0 0 {theta}"/>')
    walls.append(f'<geom type="cylinder" pos="{metres(x,y,bottom+1)}" size="{metres(outer,1)}"/>')
    return "".join(walls)


def model_xml(trace, case):
    x, y = trace["T"]
    guards = vessel(trace["S"], 50, 21, 60, 19) + vessel(trace["W"], 50, 21, 60, 19)
    if case["tube"]:
        guards += vessel(trace["T"], 78, 5.4, 38.9, 4.35)
        guards += f'<geom type="cylinder" pos="{metres(x-17,y,117)}" size=".0062 .002"/>'
        guards += f'<geom type="cylinder" pos="{metres(x,y,85)}" size=".018 .011"/>'
    else:
        guards += vessel(trace["T"], 74, 21, 60, 19)
    guards += f'<geom type="box" pos="{metres(x,y+30,37)}" size=".0635 .1065 .037"/>'
    # Two cylinders conservatively cover the immersed and upper parts of the tip.
    lower, upper = (6.6, 6.6) if case["powder"] else (1.8, 4.7)
    return f"""
    <mujoco model="T03 kinematic guards">
      <compiler angle="radian"/>
      <default><joint type="slide" limited="true"/></default>
      <worldbody>
        {guards}
        <body name="bridge">
          <joint name="Y" axis="0 1 0" range="0 .300"/>
          <geom type="box" pos=".15 .08 .32" size=".22 .016 .0195"/>
          <body name="carriage">
            <joint name="X" axis="1 0 0" range="0 .300"/>
            <geom type="box" pos="0 .023 .202" size=".0225 .011 .048"/>
            <geom type="box" pos="0 0 .354" size=".0225 .0265 .111"/>
            <body name="quill">
              <joint name="Z" axis="0 0 1" range="0 .180"/>
              <site name="tip" pos="0 0 0" size=".0002"/>
              <geom type="cylinder" pos="0 0 .01" size="{metres(lower,10)}"/>
              <geom type="cylinder" pos="0 0 .045" size="{metres(upper,25)}"/>
              <geom type="cylinder" pos="0 0 .084" size=".011 .014"/>
              <geom type="cylinder" pos="0 0 .162" size=".0065 .064"/>
            </body>
          </body>
        </body>
      </worldbody>
    </mujoco>"""


def verify(trace, case):
    model = mujoco.MjModel.from_xml_string(model_xml(trace, case))
    data = mujoco.MjData(model)
    # Positive control: aim through the source rim. A silent checker must fail.
    x, y = trace["S"]
    data.qpos[:] = np.array([y, x + 20, 100]) / 1000
    mujoco.mj_forward(model, data)
    assert data.ncon > 0, "source rim was not detected"
    max_error = 0
    for i, (x, y, z, volume) in enumerate(case["frames"]):
        data.qpos[:] = np.array([y, x, z]) / 1000
        assert np.all(data.qpos >= model.jnt_range[:, 0])
        assert np.all(data.qpos <= model.jnt_range[:, 1])
        assert 0 <= volume <= 1000.001
        mujoco.mj_forward(model, data)
        assert data.ncon == 0, (case["name"], i, data.contact.geom)
        error = np.linalg.norm(data.site("tip").xpos * 1000 - [x, y, z])
        max_error = max(max_error, float(error))
    assert max_error < 1e-6
    return dict(name=case["name"], frames=len(case["frames"]),
                max_fk_error_mm=max_error, guard_contacts=0, rim_control=True)


if __name__ == "__main__":
    payload = subprocess.check_output(["node", "test.mjs", "--traces"], cwd=Path(__file__).parent)
    trace = json.loads(payload)
    print(json.dumps(dict(mujoco=mujoco.__version__, hz=100,
                          tests=[verify(trace, c) for c in trace["defaults"]]),
                     ensure_ascii=False, indent=2))
