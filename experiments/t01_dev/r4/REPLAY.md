# T01 第四轮实验的复核与复跑方法

本轮使用已冻结的第三轮 v0 作为同场景对照，第四轮在 4 个开发种子上选优，在另外 12 个开发种子上比较。原验证集保留原件。验证和开发记录使用不同目录。下列命令在完成可编辑安装的 macOS 项目根目录运行。

[复核](#check) · [复跑](#repeat) · [来源](#sources)

<a id="check"></a>

## 如何核对归档与本机原始轨迹

本机运行目录由 Git 忽略。若保留该目录，执行以下命令。复核程序重新生成各版参数，验证第三轮和第四轮策略字节、选优、样本顺序、轨迹哈希和完整判分。第 15 帧相机图像根据同种子无扰动图重建，逐像素比较。物体真值只用于事后统计。

```sh
run=results/development/t01-20261231-r4
out=experiments/t01_dev/r4
.venv/bin/python -m discovery.verify_round4 "$run" "$out/report.json"
```

若需核对导出数据，使用新的临时目录。比较页所用原图和坐标数据保留在 frames 目录和 panel.js 中，控制程序不读取这些文件。

```sh
review=$(mktemp -d)
.venv/bin/python -m discovery.verify_round4 "$run" "$out/report.json" --export "$review"
for file in episodes.csv summary.csv components.csv panel.js; do
  cmp "$out/$file" "$review/$file"
done
diff -rq "$out/frames" "$review/frames"
```

<a id="repeat"></a>

## 如何复跑已固定的开发实验

按[预设协议](../../../discovery/ROUND4.md)运行，使用新的目录名。复跑同一批种子只用于检查可重复性。时间、压缩文件哈希和延迟可能不同，不可直接替代已归档的原件。

```sh
.venv/bin/python -m pytest -q tests/test_t01_color.py
.venv/bin/python -m discovery.run --round 4 "t01-r4-$(date -u +%Y%m%dT%H%M%SZ)"
```

<a id="sources"></a>

## 来源与口径

- [report.json](report.json) 保存输入哈希、环境、各回合评分与搜索历史。[selection.json](selection.json) 记录比较前的冻结版本。
- [episodes.csv](episodes.csv) 记录实际抓取指令、合格抓取、稳定与误选。[summary.csv](summary.csv) 按阶段、版本和条件汇总。无方块指令时定位误差留空，均值仅统计实际发出方块指令的回合。
- [components.csv](components.csv) 按种子和条件列出青色区域面积，单位为像素。按供料区全幅拉伸，在标定方块窗口外扩 2 像素的范围内统计原图和拉伸后的八连通区域，只保留至少 32 像素的区域。竖线分隔同一画面中的不同区域。
- [verify_round4.py](../../../discovery/verify_round4.py) 根据固定运动时序识别指令，按标定投影到图像。[相机干扰](../../../validation/t01/vision.py)和[诊断函数](../../../validation/t01/verify.py)与原视觉验证同源。
- [抓取目标对比页](index.html)展示 12 个场景、4 种条件的原始输入和指令投影。[第四轮报告](../2026-12-31-r4.md)汇总主要结果。
