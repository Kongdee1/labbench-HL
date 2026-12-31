"""Render an archived trace after deterministic physics replay (macOS)."""

import argparse
import csv
import gzip
import io
import subprocess
from functools import lru_cache
from pathlib import Path

import mujoco as mj
from PIL import Image, ImageDraw, ImageFont
from labbench.api import Action
from .engine import HERE, digest, Grip, Dock

EXAMPLES = {
    "drop": ("blind", "retry", 9636149061),
    "grip": ("dev2", "retry", 1330455180),
    "dock": ("dev3", "search", 1866875272),
}
INK = "#242633"
SOFT = "#565E72"
RED = "#A6473B"
LINE = "#BDC1CD"
PAPER = "#F5F6F9"


@lru_cache
def face(size, heading):
    path = "Supplemental/Songti.ttc" if heading else "STHeiti Light.ttc"
    return ImageFont.truetype("/System/Library/Fonts/" + path, size, index=1)


def panel(kind, cell, rgb, history):
    grip = kind != "dock"
    img = Image.new("RGB", (1280, 720), PAPER)
    img.paste(Image.fromarray(rgb), (0, 0))
    d = ImageDraw.Draw(img)

    def label(y, t, size=23, color=INK, heading=False):
        d.text((890, y), t, font=face(size, heading), fill=color)

    label(50, "LABBENCH    /    " + ("T01-G" if grip else "T02-D"), 20, RED)
    label(
        102,
        {"grip": "空夹后重抓", "drop": "偏心抓取滑落", "dock": "受阻后对接"}[kind],
        42,
        INK,
        True,
    )
    label(173, "俯视相机首帧丢失" if grip else "方销与方孔单侧间隙 1 mm", 21, SOFT)
    for y in (234, 412, 615):
        d.line((890, y, 1240, y), fill=LINE)
    obs = cell.observe()
    z = obs.joints_m[2] * 1000
    value = cell.trace[-1][15] * 1000
    metric = sum(obs.joints_m[3:]) * 1000 if grip else abs(obs.forces_n[2])
    label(257, ("闭合次数" if grip else "探入次数") + f"        {cell.tries:02d}")
    label(
        303,
        ("夹指开度" if grip else "竖直轴力")
        + f"        {metric:.2f} "
        + ("mm" if grip else "N"),
    )
    label(
        349,
        ("提起高度" if grip else "插入深度") + f"        {max(0,value):.2f} mm",
        23,
        RED,
    )
    limit, goal = (68, 50) if grip else (30, 20)
    history.append(max(0, value))
    label(438, ("提起高度" if grip else "插入深度") + f"  /  目标 {goal} mm", 20, SOFT)

    def top(a):
        return 580 - 95 * a / limit

    d.line((890, 580, 1232, 580), fill=LINE)
    for i in range(890, 1230, 11):
        d.line((i, top(goal), i + 6, top(goal)), fill=SOFT)
    points = [
        (890 + 342 * i / ({"grip": 224, "dock": 122, "drop": 88}[kind]), top(h))
        for i, h in enumerate(history)
    ]
    if len(points) > 1:
        d.line(points, fill=RED, width=3)
    d.ellipse(
        [points[-1][0] - 4, points[-1][1] - 4, points[-1][0] + 4, points[-1][1] + 4],
        fill=RED,
    )
    if cell.fault:
        state = "掉落，停止"
    elif kind == "drop":
        state = "偏心抓取" if cell.steps < 156 else "提起与保持"
    elif cell.finished():
        state = "稳定提起" if grip else "完成退出"
    elif grip:
        state = (
            "回位复查"
            if 155 < cell.steps <= 289
            else ("二次定位" if cell.steps > 289 else "首次抓取")
        )
    else:
        state = "退出中" if cell.seated else ("保持中" if z < 14 else "探测中")
    label(648, f"{obs.time_s:05.2f} s    /    " + state, 23)
    return img


def movie(kind, out):
    if out.exists():
        raise FileExistsError(out)
    version, mode, seed = EXAMPLES[kind]
    folder = HERE / ("grip" if kind == "drop" else kind) / version
    with (folder / "scores.csv").open() as stream:
        record = next(
            r
            for r in csv.DictReader(stream)
            if r["mode"] == mode and int(r["seed"]) == seed
        )
    raw = gzip.decompress((folder / f"{seed}.csv.gz").read_bytes())
    if digest(raw) != record["trace_sha256"]:
        raise ValueError("Action trace hash mismatch")
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        "1280x720",
        "-framerate",
        {"grip": "25", "dock": "15", "drop": "10"}[kind],
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out),
    ]
    with (Grip if kind != "dock" else Dock)(seed, record["group"]) as cell:
        cam = mj.MjvCamera()
        mj.mjv_defaultCamera(cam)
        cam.azimuth = 113
        cam.elevation = -25
        cam.lookat[:] = (-0.103, -0.046, 0.074) if kind == "grip" else (0.0, 0.0, 0.039)
        cam.distance = 0.295 if kind == "grip" else 0.131
        if kind == "drop":
            cam.lookat[:] = (-0.158, -0.090, 0.063)
            cam.distance = 0.205
            cam.azimuth = 153
        history = []
        with (
            mj.Renderer(cell._model, height=720, width=848) as renderer,
            subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc,
        ):
            for i, r in enumerate(csv.DictReader(io.StringIO(raw.decode()))):
                cell.apply(Action(*(float(r[k]) for k in ("x", "y", "z", "gap"))))
                if cell.trace[-1][15] != float(r["progress_m"]):
                    raise ValueError("Replay mismatch")
                if i % 2 == 0 or cell.steps == int(record["steps"]):
                    renderer.update_scene(cell._data, camera=cam)
                    frame = panel(kind, cell, renderer.render(), history)
                    proc.stdin.write(frame.tobytes())
            if cell.result()["reason"] != record["reason"]:
                raise ValueError("Replay failed")
            for _ in range(20):
                proc.stdin.write(frame.tobytes())
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError("ffmpeg encoding failed")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("kind", choices=EXAMPLES)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    movie(args.kind, args.out)
