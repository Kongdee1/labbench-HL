# T01 抓取与分拣工作台操作指南

保留 XYZ 机械手、平行夹指和接触仿真。T01-dev-1 支持独立判分、受限策略进程和公开场景下的自动搜索。以下命令和截图属于 T01，开发结果与[第三轮](../../experiments/t01_validation/README.md)和[第五轮独立验证](../../experiments/t01_validation/r5/README.md)分开记录。

[独立判据](../../docs/BENCHMARK.md#evaluation) · [策略搜索](../../discovery/README.md) · [第五轮白带识别](../../experiments/t01_dev/2026-12-31-r5.md) · [第四轮目标对比](../../experiments/t01_dev/r4/index.html) · [第三轮白带识别](../../experiments/t01_dev/2026-12-31-r3.md) · [第二轮分拣对比](../../experiments/t01_dev/2026-12-31-r2.md) · [首轮分拣结果](../../experiments/t01_dev/README.md) · [首轮抓取实验](../../experiments/grip_check/README.md) · [启动工作台](#start) · [键盘操作](#keys) · [验证与复现](#check) · [项目资料](../README.md)

[T01-G 偏心抓取与重抓](../../experiments/contact/v2/grip/README.md)单独验证持稳和丢帧处置，与本页双件分拣分开计分。[v1 历史记录](../../experiments/contact/grip/README.md)保留原判据。

![正面相机显示桌面上方的龙门和夹指，左侧有橙色样品瓶和青色方块，右侧有对应颜色的双槽样品架](../../assets/t01.png)

图中两件样品已经落稳，夹指仍位于中央。来源为 [T01 原始仿真帧](../../assets/t01.png)，开发种子 42，仿真时间 0.5 s，未裁切。

<a id="start"></a>

## 如何在 Apple Silicon 上启动

以下命令在仓库根目录运行。已验证环境为 macOS arm64 和 Python 3.13.5。窗口及 RGB 需要图形会话与 OpenGL，物理步进可关闭图像。当前工作区已安装时只需执行最后一行。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -c configs/requirements-macos-arm64.txt -e '.[test]'
.venv/bin/python -m pip check
.venv/bin/labbench --seed 42
```

其他平台可在独立虚拟环境执行 `.venv/bin/python -m pip install -e '.[test]'` 让安装器选择依赖。仅本机锁定组合经过验证。

<a id="keys"></a>

## 如何操作夹爪

先在高处对齐物体，再下移和闭合夹指。窗口左上角显示仿真时间、位置和开度，单位为秒和毫米。切换视角可检查深度。关闭窗口或按 Esc 退出。

| 按键 | 操作 |
|---|---|
| A / D | 左移 / 右移 |
| S / W | 向前 / 向后 |
| Q / E | 下降 / 上升 |
| J / K | 闭合 / 张开 |
| Tab / R | 切换视角 / 重置同一场景 |

<a id="check"></a>

## 如何验证与复现

以下命令分别运行测试、短时启动窗口、保存 RGB 图和记录重力诊断。诊断需在有提交历史的 Git 工作区运行。为另一次记录指定新文件名可保留原件。

```sh
.venv/bin/python -m pytest -q
.venv/bin/labbench --seed 42 --frames 10
.venv/bin/labbench --seed 42 --snapshot results/t01-42.png
.venv/bin/python scripts/check_m1.py > results/physics-$(date -u +%Y%m%dT%H%M%SZ).json
```

下面的例子仅推进一个控制周期，省略图像。启用 RGB 时使用 `Workcell()`。

```python
from labbench.api import Action
from labbench.sim import Workcell

with Workcell(rgb=False) as env:
    observation = env.reset(seed=42)
    observation = env.step(Action(x=0.02, y=0.0, z=0.10, gap=0.07))
    print(observation.time_s, observation.joints_m)
```

<a id="docs"></a>

## 源码与记录

[工作台模型](../../labbench/workcell.xml) · [控制接口](../../labbench/api.py) · [验证方案](../../validation/t01/README.md) · [物理诊断](../../experiments/2026-12-31-m1-physics.md) · [项目首页](../../README.md)
