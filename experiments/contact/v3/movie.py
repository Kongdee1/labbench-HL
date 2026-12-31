"""Synchronized close-ups of six independent nominal physics runs (macOS)."""

from pathlib import Path
import json
import subprocess
import argparse
import tempfile

import mujoco as mj
from PIL import Image, ImageDraw
from ..movie import face, INK, SOFT, RED, PAPER
from .model import PARTS, HERE
from .bench import trial

NAMES = ["ep15", "ep20", "c15", "p96", "p384", "c50"]
PHASES = dict(
    start="静置",
    approach="接近",
    close="闭合",
    lift="提起与保持",
    transfer="水平转移",
    seat="对准支座",
    release="松开",
    retreat="撤离与检查",
)


def record(name, folder, expected):
    renderer = None
    cam = mj.MjvCamera()
    mj.mjv_defaultCamera(cam)
    plate = name.startswith("p")
    big = name.startswith("c")
    cam.azimuth = 111 if plate else 104
    cam.elevation = -33 if plate else -16
    cam.distance = 0.279 if plate else 0.273 if big else 0.165
    cam.lookat[:] = (0, 0, 0.043 if plate else 0.092 if big else 0.057)
    phases = []

    def capture(m, d, phase):
        nonlocal renderer
        if renderer is None:
            renderer = mj.Renderer(m, height=364, width=560)
            return
        cam.lookat[0] = d.qpos[0] * 0.84
        renderer.update_scene(d, camera=cam)
        image = Image.fromarray(renderer.render())
        image.save(folder / f"{name}_{len(phases)}.png", compress_level=1)
        phases.append(phase)

    try:
        row = trial(name, 0, render=capture)
        if json.loads(json.dumps(row)) != expected:
            raise RuntimeError(name + " replay mismatch")
    finally:
        if renderer:
            renderer.close()
    return phases


def movie(path, archive):
    if path.exists():
        raise FileExistsError(path)
    rows = [json.loads(line) for line in archive.read_text().splitlines()]
    ref = {r["name"]: r for r in rows if not r["seed"] and r["step_ms"] == 1}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        data = {n: record(n, folder, ref[n]) for n in NAMES}
        canvas = Image.new("RGB", (1760, 1010), PAPER)
        draw = ImageDraw.Draw(canvas)
        draw.text((24, 12), "六种空耗材的抓取与落座", font=face(40, True), fill=INK)
        for j, n in enumerate(NAMES):
            x = 24 + j % 3 * 576
            y = 87 + j // 3 * 434
            draw.text((x, y), PARTS[n]["label"], font=face(24, False), fill=INK)
        draw.text(
            (24, 961),
            "MuJoCo    /    标称工况    ·    各画面独立仿真，镜头随夹爪移动，比例不同",
            font=face(21, False),
            fill=SOFT,
        )
        cmd = "ffmpeg -v error -nostdin -n -f rawvideo -pixel_format rgb24 -video_size 1760x1010 -framerate 25 -i - -an -c:v libx264 -crf 17 -pix_fmt yuv420p -movflags +faststart".split()
        with subprocess.Popen([*cmd, str(path)], stdin=subprocess.PIPE) as proc:
            for i, phase in enumerate(data[NAMES[0]]):
                img = canvas.copy()
                d = ImageDraw.Draw(img)
                d.text(
                    (1736, 25),
                    f"{PHASES[phase]}     /     {i*.04:05.2f} s",
                    font=face(28, False),
                    anchor="ra",
                    fill=RED,
                )
                for j, n in enumerate(NAMES):
                    with Image.open(folder / f"{n}_{i}.png") as panel:
                        img.paste(panel, (24 + j % 3 * 576, 127 + j // 3 * 434))
                proc.stdin.write(img.tobytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("encode failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--archive", type=Path, default=HERE / "sensitivity/rows.jsonl")
    a = parser.parse_args()
    movie(a.path, a.archive)
