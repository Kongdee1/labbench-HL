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


def cylinder(x, y, z, r, h):
    return f'<geom type="cylinder" pos="{metres(x, y, z)}" size="{metres(r, h / 2)}"/>'


def box(x, y, z, w, d, h):
    return f'<geom type="box" pos="{metres(x, y, z)}" size="{metres(w / 2, d / 2, h / 2)}"/>'


def xml(trace, case, mounted, tip, consumed):
    """Static geometry per attachment phase. Intended face contacts have a small seating gap."""
    x, y = trace["T"]
    fixed = [vessel(trace["S"], 50, 21, 60, 19), vessel(trace["W"], 50, 21, 60, 19),
             box(x, y + 30, 37, 128, 214, 74), box(*trace["BIN"], 41.5, 58, 58, 83),
             box(*trace["DUST"], 32, 39, 39, 64), box(*trace["rack"], 5.95, 58, 58, 11.9)]
    if case["tube"]:
        fixed += [vessel(trace["T"], 78, 5.4, 38.9, 4.35), cylinder(x-17,y,117,6.2,4),
                  cylinder(x,y,85,18,22)]
    else:
        fixed.append(vessel(trace["T"], 74, 21, 60, 19))
    # 12 mm pitch rack. Each 10 mm socket leaves a 2 mm web between bores.
    for pd in [False, True]:
        rx, ry = trace["pdRack" if pd else "rack"]
        if pd:
            fixed.append(box(rx,ry,5.95,58,58,11.9))
        for k in [-24,-12,0,12,24]:
            fixed += [box(rx+k,ry,74,2,56,3), box(rx,ry+k,74,56,2,3)]
        active = not case["powder"] and pd == case["pd"]
        radius, height = (4.7, 70.4) if pd else (4.6, 70)
        sockets = trace["pdTips" if pd else "tips"]
        for j, (tx, ty) in enumerate(sockets[consumed if active else 0:]):
            if mounted and active and not tip and j == 0:
                fixed.append(vessel((tx,ty),76,radius,height-64,3.8))
            else:
                fixed.append(cylinder(tx,ty,12+height/2,radius,height))
    rest = trace["parked"]
    for i, (dx, dy) in enumerate(trace["docks"]):
        fixed += [box(dx,dy,9,64,56,18), box(dx,dy+22,56,40,5,88)]
        for side in [-1, 1]:
            fixed += [box(dx+side*25,dy,63,6,24,102), box(dx+side*22,dy,111.5,11,27,5.8)]
        if not mounted or i != case["slot"]:
            fixed += [cylinder(dx,dy,rest+96.2,22.5,7.4), cylinder(dx,dy,rest+46,14,92)]
    moving = [cylinder(0,0,104.85,22.5,9.5), box(0,0,124,50,20,30),
              cylinder(0,0,237,12,198)]
    if mounted:
        moving += [cylinder(0,0,96.3,22.5,7.4), cylinder(0,0,86.3,14,12.6)]
        if case["powder"]:
            moving += [cylinder(0,0,40,12.4,80)]
        else:
            moving += [cylinder(0,0,75.6,9,9), cylinder(0,0,70,3.7,3)]
            if tip:
                moving += [cylinder(0,0,35.2,4.7,70.4) if case["pd"] else cylinder(0,0,35,4.6,70)]
    return f"""
    <mujoco model="V5 XYZ">
      <compiler angle="radian"/>
      <default><joint type="slide" limited="true"/></default>
      <worldbody>
        {''.join(fixed)}
        <body name="bridge">
          <joint name="Y" axis="0 1 0" range="0 .300"/>
          {box(150,80,320,440,32,39)}
          <body name="carriage">
            <joint name="X" axis="1 0 0" range="0 .300"/>
            {box(0,39,317,40,15,252)}
            <body name="quill">
              <joint name="Z" axis="0 0 1" range="0 .180"/>
              <site name="datum" pos="0 0 0" size=".0002"/>
              {''.join(moving)}
            </body>
          </body>
        </body>
      </worldbody>
    </mujoco>"""


def verify(trace, case):
    phases = {}
    max_error = 0
    for i, (x, y, z, mounted, tip, tips) in enumerate(case["frames"]):
        phase = mounted, tip, tips
        if phase not in phases:
            model = mujoco.MjModel.from_xml_string(xml(trace, case, *phase))
            data = mujoco.MjData(model)
            phases[phase] = model, data
            # Shift the flange into a neighbouring parked head as a positive control.
            dx, dy = trace["docks"][(case["slot"]+1) % len(trace["docks"])]
            data.qpos[:] = np.array([dy, dx, trace["parked"]-4]) / 1000
            mujoco.mj_forward(model, data)
            assert data.ncon > 0, "overtravel into an occupied tool position was missed"
        model, data = phases[phase]
        data.qpos[:] = np.array([y, x, z]) / 1000
        assert np.all(data.qpos >= model.jnt_range[:, 0])
        assert np.all(data.qpos <= model.jnt_range[:, 1])
        mujoco.mj_forward(model, data)
        assert data.ncon == 0, (case["name"], i, data.qpos, phase, data.contact.geom)
        error = np.linalg.norm(data.site("datum").xpos * 1000 - [x, y, z])
        max_error = max(max_error, float(error))
    assert max_error < 1e-6
    return dict(name=case["name"], frames=len(case["frames"]),
                max_fk_error_mm=max_error, guard_contacts=0, overtravel_controls=len(phases))


if __name__ == "__main__":
    payload = subprocess.check_output(["node", "test.mjs", "--traces"], cwd=Path(__file__).parent)
    trace = json.loads(payload)
    print(json.dumps(dict(mujoco=mujoco.__version__, hz=100,
                          tests=[verify(trace, case) for case in trace["defaults"]]),
                     ensure_ascii=False, indent=2))
