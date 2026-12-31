"""Silent DH1 replay from archived qpos. Only the external spectator camera is changed."""

import json
from pathlib import Path
import subprocess

import mujoco as mj
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .physics import create, sample, HUES
from .run import D, audit

FONT = "/System/Library/Fonts/"
SANS = FONT + "Hiragino Sans GB.ttc"
SONG = FONT + "Supplemental/Songti.ttc"
BG, INK, SOFT, RULE, RUST = "#F5F6F9", "#242633", "#565E72", "#BDC1CD", "#A6473B"
FPS = 24
SPEED = 2


def replay(base, raw, key, title_label):
    case = json.loads((base / "validation.json").read_text())[key]
    rec = next(
        r
        for r in json.loads((raw / "report.json").read_text())["trials"]
        if r["case_id"] == key
    )
    folder = raw / key
    audit(folder, case, rec, rec["sha256"])
    scene = sample(**case)
    model, data = create(scene)
    view = model.cam("view")
    view.fovy[0] = 18
    view.pos[:] = [0, -0.78, 0.48]
    a = np.arctan2(0.78, 0.48 - 0.070) / 2
    view.quat[:] = [np.cos(a), np.sin(a), 0, 0]
    title = ImageFont.truetype(SONG, 48, index=1)
    head = ImageFont.truetype(SANS, 26, index=2)
    body = ImageFont.truetype(SANS, 22)
    small = ImageFont.truetype(SANS, 18)
    codec = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1440x810",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(base / "return.mp4"),
    ]
    total = sum(leg["steps"] for leg in rec["legs"])
    before = 0
    with (
        subprocess.Popen(codec, stdin=subprocess.PIPE) as writer,
        mj.Renderer(model, height=540, width=960) as renderer,
    ):
        for i, leg in enumerate(rec["legs"]):
            q0 = np.load(folder / f"{i}.npz")
            q, flags = q0["q"], q0["flags"]
            source, dest = leg["direction"]
            model.geom("order").rgba[:3] = np.fromstring(HUES[dest], sep=" ")
            photo = Image.open(folder / f"{i}.png").resize(
                (368, 207), Image.Resampling.LANCZOS
            )
            blank = Image.new("RGB", (1440, 810), BG)
            b = ImageDraw.Draw(blank)
            b.text((40, 32), "送达后，原地重新识别并取回", fill=INK, font=title)
            b.text(
                (1400, 62),
                f"DH1    /    {title_label}    /    2 倍速",
                fill=SOFT,
                font=body,
                anchor="rm",
            )
            b.line((40, 107, 1400, 107), fill=RULE, width=2)
            b.text(
                (1032, 140),
                ("01   去程" if i == 0 else "02   取回") + f"    {source} → {dest}",
                font=head,
                fill=RUST,
            )
            b.text((1032, 196), "本程首帧   /   策略实际输入", font=small, fill=SOFT)
            blank.paste(photo, (1032, 231))
            b.text((1032, 465), "接触与位置   /   仅供复核", font=small, fill=SOFT)
            b.line((1032, 505, 1400, 505), fill=RULE)
            b.text(
                (40, 765),
                "左图为仿真轨迹重放。首程结束后保留盒子位置与姿态，只更换工单并重新拍照。",
                font=small,
                fill=SOFT,
            )
            b.text(
                (1400, 765),
                "MuJoCo    /    1 ms 采样",
                font=small,
                anchor="ra",
                fill=SOFT,
            )
            end = leg["steps"]
            for step in (
                np.linspace(0, end, 1 + round(FPS * end / (1000 * SPEED)))
                .round()
                .astype(int)
            ):
                data.qpos[:] = q[step]
                mj.mj_forward(model, data)
                renderer.update_scene(data, camera="view")
                frame = blank.copy()
                frame.paste(Image.fromarray(renderer.render()), (40, 135))
                g = ImageDraw.Draw(frame)
                bits = int(flags[step])
                label = (
                    "双指夹持"
                    if bits & 3 == 3
                    else ("单指接触" if bits & 3 else "已松开")
                )
                support = "A 座" if bits & 8 else ("B 座" if bits & 16 else "离座")
                err = np.linalg.norm(q[step, 5:7] - scene.seats[dest]) * 1000
                for n, (k, v) in enumerate(
                    [
                        ("夹爪", label),
                        ("盒底支撑", support),
                        ("距目标中心", f"{err:.2f} mm"),
                    ]
                ):
                    y = 523 + 47 * n
                    g.text((1032, y), k, font=body, fill=SOFT)
                    g.text((1400, y), v, font=body, fill=INK, anchor="ra")
                t = before + step
                g.line((40, 714, 1000, 714), fill=RULE, width=5)
                g.line((40, 714, 40 + 960 * t / total, 714), fill=RUST, width=5)
                x = 40 + 960 * rec["legs"][0]["steps"] / total
                g.line((x, 704, x, 724), fill=INK, width=2)
                g.text(
                    (1032, 702),
                    "本程通过" if step == end else "仿真时间",
                    fill=INK,
                    font=body,
                )
                g.text(
                    (1400, 702),
                    f"{t/1000:.2f}  /  {total/1000:.2f} s",
                    fill=INK,
                    font=body,
                    anchor="ra",
                )
                for _ in range(FPS if step == end else 1):
                    writer.stdin.write(frame.tobytes())
            before += end
    if writer.returncode:
        raise RuntimeError(writer.returncode)


if __name__ == "__main__":
    replay(
        D,
        Path("results/validation/dh1-validation/h1"),
        "mechanical-01",
        "h1    +    机械扰动 01",
    )
    replay(
        D / "vision",
        Path("results/dh1-vision/validation/dh1-validation/h2"),
        "dim-24",
        "h2    +    低对比度 24",
    )
