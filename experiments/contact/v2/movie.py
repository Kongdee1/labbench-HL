"""Paired, time-synchronized physics replay of public validation commands on macOS."""

import argparse
from contextlib import ExitStack
from itertools import islice
from pathlib import Path
import subprocess

import mujoco as mj
from PIL import Image, ImageDraw
from labbench.api import Action
from ..movie import face, INK, SOFT, RED, LINE, PAPER
from .audit import dataset, replay
from .run import key, fixture


def actions(moves):
    for n, *a in moves:
        for _ in range(n):
            yield Action(*a)


class View:
    def __init__(self, stack, task, row, moves):
        replay((task, row, moves))
        self.row = row
        self.seq = actions(moves)
        self.grip = task == "grip"
        self.cell = c = stack.enter_context(
            fixture(task, int(row["seed"]), row["group"])
        )
        self.renderer = stack.enter_context(
            mj.Renderer(c._model, height=410, width=600)
        )
        self.cam = cam = mj.MjvCamera()
        mj.mjv_defaultCamera(cam)
        cam.azimuth = 157 if self.grip else 115
        cam.elevation = -24 if self.grip else -28
        cam.distance = 0.216 if self.grip else 0.131
        cam.lookat[:] = (
            (*c._data.body("vial").xpos[:2], 0.067) if self.grip else (0, 0, 0.041)
        )
        self.history = []
        self.done = False

    def draw(self, image, x, stride, count):
        c = self.cell
        if not self.done:
            for a in islice(self.seq, stride):
                c.apply(a)
            self.renderer.update_scene(c._data, camera=self.cam)
            self.photo = Image.fromarray(self.renderer.render())
            self.done = c.steps == int(self.row["steps"])
            self.history.append(max(0, c.trace[-1][15] * 1000))
        image.paste(self.photo, (x, 138))
        draw = ImageDraw.Draw(image)
        label = (
            self.row["version"]
            + "    "
            + (
                ("缺图时按粗定位下探" if self.grip else "固定阈值搜索")
                if x == 28
                else ("原点补拍后再下探" if self.grip else "空载校零，卸载后纠偏")
            )
        )
        draw.text((x, 94), label, font=face(24, False), fill=INK)
        if self.done:
            state = {
                "drop": "掉落",
                "ok": "抓稳" if self.grip else "已退出，合格",
                "incomplete": "未完成",
            }.get(self.row["reason"], self.row["reason"]) + " · 定格"
        else:
            state = (
                f"倾角  {c.trace[-1][16]:.1f}°"
                if self.grip
                else f"第 {c.tries} 次探入"
                if c.tries
                else "准备"
            )
        draw.text(
            (x, 560),
            f"{c.steps*.02:.2f} s     {self.history[-1]:.1f} mm",
            font=face(22, False),
            fill=INK,
        )
        draw.text(
            (x + 598, 560),
            state,
            font=face(22, False),
            fill=RED if self.done else SOFT,
            anchor="ra",
        )
        target = 50 if self.grip else 20

        def y(h):
            return 657 - 48 * h / target

        draw.line((x, 657, x + 598, 657), fill=LINE)
        for offset in range(0, 598, 12):
            draw.line((x + offset, 609, x + offset + 6, 609), fill=SOFT)
        pts = [(x + 598 * (i + 1) / count, y(h)) for i, h in enumerate(self.history)]
        if len(pts) > 1:
            draw.line(pts, fill=RED, width=3)
        u, v = pts[-1]
        draw.ellipse((u - 4, v - 4, u + 4, v + 4), fill=RED)


def movie(task, seed, path):
    grip = task == "grip"
    group = "blind" if grip else "combined"
    rows, moves = dataset(task)
    pair = [r for r in rows if int(r["seed"]) == seed and r["group"] == group]
    a, b = pair
    assert (a["version"], b["version"]) == ("v1", "v2")
    stride = 2 if grip else 4
    count = (max(sum(t[0] for t in moves[key(r)]) for r in pair) + stride - 1) // stride
    image = Image.new("RGB", (1280, 720), PAPER)
    d = ImageDraw.Draw(image)
    title = "偏心抓取  /  首帧丢失" if grip else "方销对接  /  联合误差"
    note = (
        f"粗定位 Y 偏差  {float(a['dy_mm']):+.2f} mm"
        if grip
        else f"偏航  {float(a['yaw']):+.2f}°    延迟  {int(a['delay'])*20} ms"
    )
    d.text((28, 16), title, font=face(42, True), fill=INK)
    d.text((1250, 36), note, font=face(22, False), fill=SOFT, anchor="ra")
    d.line((28, 80, 1252, 80), fill=LINE)
    axis = "提起高度  /  虚线 50 mm" if grip else "插入深度  /  虚线 20 mm"
    d.text((28, 675), axis, font=face(19, False), fill=SOFT)
    d.text(
        (1250, 675),
        f"MuJoCo    {stride//2}×     ·     公开验证    {seed}",
        font=face(19, False),
        fill=SOFT,
        anchor="ra",
    )
    cmd = "ffmpeg -v error -nostdin -n -f rawvideo -pixel_format rgb24 -video_size 1280x720 -framerate 25 -i - -an -c:v libx264 -crf 17 -pix_fmt yuv420p -movflags +faststart".split()
    with ExitStack() as stack:
        panels = [View(stack, task, r, moves[key(r)]) for r in pair]
        with subprocess.Popen([*cmd, str(path)], stdin=subprocess.PIPE) as proc:
            for _ in range(count):
                frame = image.copy()
                for panel, x in zip(panels, (28, 652)):
                    panel.draw(frame, x, stride, count)
                proc.stdin.write(frame.tobytes())
            for _ in range(30):
                proc.stdin.write(frame.tobytes())
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError("Video encode failed")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=("grip", "dock"))
    p.add_argument("seed", type=int)
    p.add_argument("path", type=Path)
    args = p.parse_args()
    movie(args.task, args.seed, args.path)
