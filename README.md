# LabBench-HL · 自适应固液称量与交付

首个正式研究项目为 T03。机器人从指定来源取样，转移到正确容器，依据接收端天平反馈决定是否补加或回吸。新版纯水仿真将多取的水排入独立废液缸，再复称核验。烧杯预先就位，尚未验证实物或运行 HL 搜索。

**[打开双路称量三维回放](experiments/t03_water/v3/water-station.html)** · [第三轮验收与复现](experiments/t03_water/v3/README.md) · [第二版超量回吸视频](experiments/t03_water/v2/water-over.mp4) · [第二版对照](experiments/t03_water/v2/README.md) · [第一版记录](experiments/t03_water/README.md)

![主秤与参照相差 119 mg，仿真工作站停止回吸](experiments/t03_water/v3/preview.png)

图为[第三版回放](experiments/t03_water/v3/water-station.html)的首轮判定截图。点击“首轮判定”可复查两路分歧。两路同时偏高时仍有误回吸风险。

[交互研究方案](docs/t03/index.html) · [调研原文](docs/t03/README.md) · [研究假设](docs/t03/README.md#s07) · [实施计划](docs/t03/README.md#s10) · [质量模型](labbench/gravimetry.py) · [T01 工作台](#t01)

已安装环境中可运行 `.venv/bin/python -m pytest -q tests/test_gravimetry.py tests/test_water_station.py tests/test_water_response.py tests/test_water_crosscheck.py` 核对 T03 模型。交互报告在本地浏览器中打开，GitHub 在线阅读请使用 Markdown 原文。

<a id="t01"></a>

## T01 前期工作台与抓取实验

保留 XYZ 机械手、平行夹指和接触仿真。T01-dev-1 支持独立判分、受限策略进程和公开场景下的自动搜索。以下命令和截图属于 T01，结果只供开发诊断。

[独立判据](docs/BENCHMARK.md#evaluation) · [策略搜索](discovery/README.md) · [第三轮白带识别](experiments/t01_dev/2026-12-31-r3.md) · [第二轮分拣对比](experiments/t01_dev/2026-12-31-r2.md) · [首轮分拣结果](experiments/t01_dev/README.md) · [首轮抓取实验](experiments/grip_check/README.md) · [启动工作台](#start) · [键盘操作](#keys) · [验证与复现](#check) · [项目资料](#docs)

![正面相机显示桌面上方的龙门和夹指，左侧有橙色样品瓶和青色方块，右侧有对应颜色的双槽样品架](assets/t01.png)

图中两件样品已经落稳，夹指仍位于中央。来源为 [T01 原始仿真帧](assets/t01.png)，开发种子 42，仿真时间 0.5 s，未裁切。

<a id="start"></a>

## 如何在 Apple Silicon 上启动

在仓库根目录运行。已验证环境为 macOS arm64 和 Python 3.13.5。窗口及 RGB 需要图形会话与 OpenGL，物理步进可关闭图像。当前工作区已安装时只需执行最后一行。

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

## 项目资料与来源

- [PROJECT_SPEC.md](docs/PROJECT_SPEC.md) 概述研究目标、开发流程与当前边界。[ROADMAP.md](docs/ROADMAP.md) 列出验收标准和下一阶段。
- [BENCHMARK.md](docs/BENCHMARK.md) 说明 T01 开发场景和轨道隔离。[HARDWARE_SPEC.md](docs/HARDWARE_SPEC.md) 给出单位、坐标、限位和实物授权条件。
- [REFERENCES.md](docs/REFERENCES.md) 列出上游源码、许可与依赖。[PROJECT_BRIEF.md](docs/sources/PROJECT_BRIEF.md) 是原始需求存档。[AGENTS.md](AGENTS.md) 规定研究边界。
- [requirements-macos-arm64.txt](configs/requirements-macos-arm64.txt) 锁定本机依赖。[development.toml](labbench/development.toml) 设置公开场景分布。[实验记录](experiments/README.md) 保存已审阅的诊断。
