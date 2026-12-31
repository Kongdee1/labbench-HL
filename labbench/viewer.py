"""Interactive engineering viewer. Keyboard controls use the normal motor path."""

import time

import glfw
import mujoco as mj
import numpy as np

from .api import Action
from .sim import Workcell


def jog(target: Action, pressed, dt: float) -> Action:
    def axis(value, positive, negative, speed, lo, hi):
        change = int(pressed(positive)) - int(pressed(negative))
        return float(np.clip(value + change * speed * dt, lo, hi))

    return Action(
        axis(target.x, glfw.KEY_D, glfw.KEY_A, 0.13, -0.23, 0.23),
        axis(target.y, glfw.KEY_W, glfw.KEY_S, 0.13, -0.16, 0.16),
        axis(target.z, glfw.KEY_E, glfw.KEY_Q, 0.09, 0.002, 0.15),
        axis(target.gap, glfw.KEY_K, glfw.KEY_J, 0.06, 0.002, 0.072),
    )


def run(seed: int, frames: int | None = None):
    if not glfw.init():
        raise RuntimeError("GLFW needs an active desktop and OpenGL")
    try:
        window = glfw.create_window(
            960, 720, f"LabBench-HL    /    T01    /    Seed {seed}", None, None
        )
        if not window:
            raise RuntimeError("Unable to create a GLFW window")
        glfw.make_context_current(window)
        glfw.swap_interval(0)
        with Workcell(rgb=False) as cell:
            cell.reset(seed=seed)
            _loop(window, cell, seed, frames)
    finally:
        glfw.terminate()


def _loop(window, cell, seed, frames):
    model, data = cell._model, cell._data
    scene = mj.MjvScene(model, maxgeom=500)
    options, camera = mj.MjvOption(), mj.MjvCamera()
    camera.type = mj.mjtCamera.mjCAMERA_FIXED
    camera.fixedcamid = 0
    context = mj.MjrContext(model, mj.mjtFontScale.mjFONTSCALE_150)
    target = Action()

    def key_event(_, key, scancode, event, mods):
        nonlocal target
        if event != glfw.PRESS:
            return
        if key == glfw.KEY_ESCAPE:
            glfw.set_window_should_close(window, True)
        elif key == glfw.KEY_TAB:
            camera.fixedcamid = 1 - camera.fixedcamid
        elif key == glfw.KEY_R:
            target = Action()
            cell.restart()

    glfw.set_key_callback(window, key_event)
    try:
        count = 0
        while not glfw.window_should_close(window) and (
            frames is None or count < frames
        ):
            start = time.monotonic()
            glfw.poll_events()
            target = jog(target, lambda key: glfw.get_key(window, key), cell.period_s)
            obs = cell.step(target)
            mj.mjv_updateScene(
                model, data, options, None, camera, mj.mjtCatBit.mjCAT_ALL, scene
            )
            rect = mj.MjrRect(0, 0, *glfw.get_framebuffer_size(window))
            mj.mjr_render(rect, scene, context)
            x, y, z, left, right = obs.joints_m
            status = (
                f"Seed {seed}    {obs.time_s:.2f} s      XYZ (mm)  "
                f"{x*1000:.1f}   {y*1000:.1f}   {z*1000:.1f}      Gap  {(left+right)*1000:.1f} mm"
            )
            mj.mjr_overlay(
                mj.mjtFont.mjFONT_NORMAL,
                mj.mjtGridPos.mjGRID_TOPLEFT,
                rect,
                status,
                "",
                context,
            )
            mj.mjr_overlay(
                mj.mjtFont.mjFONT_NORMAL,
                mj.mjtGridPos.mjGRID_BOTTOMLEFT,
                rect,
                "A/D  X     S/W  Y     Q/E  Z     J/K  Grip     Tab  View     R  Reset     Esc  Exit",
                "",
                context,
            )
            glfw.swap_buffers(window)
            count += 1
            time.sleep(max(0, start + cell.period_s - time.monotonic()))
    finally:
        context.free()
