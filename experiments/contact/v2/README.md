# 接触任务 v2 通过公开仿真验证，抓取仍依赖有效图像，对接仍有贴壁失败

2026-12-31 UTC，偏心抓取改为下探前补拍，方销对接加入角度、制造公差和传感器误差。两项策略独立冻结、分别验收。结果限于公开 MuJoCo 仿真，尚未进行独立最终评估或实物试验。

[v3 空耗材机械核验](../v3/README.md)单列新的工装和对照结果。

[两项结果](#results) · [复现](#run) · [来源](#sources)

<a id="results"></a>

## 新旧程序在相同场景下表现如何

| 任务 | 主验证 v1 → v2 | 重点条件 v1 → v2 | 附加诊断 | 对照视频 |
|---|---|---|---|---|
| [偏心抓取](grip/README.md) | 312/320 → 320/320 | 偏心丢首帧，掉落 3/128 → 0/128 | 连续无图，v2 停止 32/32 | [同场回放](grip/demo.mp4) |
| [方销对接](dock/README.md) | 234/320 → 318/320 | 角度、公差、读数联合，成功 22/64 → 63/64 | 双倍扰动和 40 ms 延迟，v2 完成 63/64 | [同场回放](dock/demo.mp4) |

[预案](PROTOCOL.md)在开发前提交。v1 列由冻结的旧程序在新工装中重跑，抓取延长保持时间，对接改变了几何和反馈条件。[原 v1 结果](../README.md)单独保留。两项新版在本轮均无预设违规。视频各选一个两版表现不同的场景，所有完成和失败记录都在分项报告中。

<a id="run"></a>

## 如何核对每条轨迹和失败原因

在仓库根目录按[安装说明](../../../README.md#start)准备环境。存档使用 macOS arm64、Python 3.13.5、MuJoCo 3.17.0、NumPy 2.6.0。复核脚本按压缩动作序列重建物理状态，比对每场轨迹哈希、结果和验收结论。它不重新推断控制动作。原始依赖和参数见[抓取清单](grip/validation/manifest.json)及[对接清单](dock/validation/manifest.json)。

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m experiments.contact.v2.audit grip
.venv/bin/python -m experiments.contact.v2.audit dock
.venv/bin/python -m experiments.contact.v2.diagnose
```

要评估冻结的两版程序在新抽取的公开场景上的表现，使用干净工作树和新输出目录。每次运行都会记录新的随机根，分数会随样本变化。生成视频需要 FFmpeg 及 macOS 宋体和黑体。

```sh
.venv/bin/python -m experiments.contact.v2.run grip validate results/grip-new
.venv/bin/python -m experiments.contact.v2.run dock validate results/dock-new
.venv/bin/python -m experiments.contact.v2.movie grip 139112221719 results/grip-pair.mp4
.venv/bin/python -m experiments.contact.v2.movie dock 137449526530 results/dock-pair.mp4
```

<a id="sources"></a>

## 来源与版本

[PROTOCOL.md](PROTOCOL.md) · [工装与误差模型](fixtures.py) · [运行和验收](run.py) · [复核程序](audit.py) · [视频生成](movie.py) · [回归测试](../../../tests/test_contact_v2.py) · [抓取汇总](grip/validation/summary.json) · [对接汇总](dock/validation/summary.json) · [原始任务索引](../../README.md)
