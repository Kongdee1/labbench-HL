# LabBench-HL 实验与回放索引

本目录归档可复核的实验方案、数据和报告。[总路线图](../docs/ROADMAP.md#tasks)说明 T01 抓取与 T03 称量等任务各自走到哪一步。[首台样机](../docs/transfer/README.md)处于计划阶段。开发、验证和演示记录分开阅读，日常运行输出留在 [results](../results/README.md)。

[五层实验室](multilevel/v1/README.md) · [当前待办](../TODO.md) · [新建实验](#new) · [T03 称量](#water) · [T01 分拣](#sorting) · [M1 物理验证](#observed) · [项目首页](../README.md)

## 多层实验室原型

[三车结构改版 v3](multilevel/v3/index.html)可以拆看五项结构，按同工况切换 v2 与 v3。[配对报告](multilevel/v3/README.md)与[逐组数据](multilevel/v3/comparison.csv)分开记录原判分和实际落座。

[三车接触回放](multilevel/v2/index.html)可定位首次碰撞、伸叉换向和交接异常。[v2 检查报告](multilevel/v2/README.md)记录 63 条动力学轨迹和[五项装配及稳定性问题](../library/review-v2.json)。

[五层三维仿真](multilevel/v1/index.html)展示三台升降车、三个工作站、不同瓶高与两种异常。[验证记录](multilevel/v1/README.md#checks)与[暂用器材库](../library/README.md)分别说明运动学边界和选型差异。

<a id="water"></a>

## T03 称量与分配

[T03-P4.1 双标准与颗粒复核](t03_precision/p4/README.md)验证组合偏差及相关纹理误拒。[报告](t03_precision/p4/output/pdf/T03-P4.pdf) · [42 个回放](t03_precision/p4/index.html) · [独立验证记录](t03_precision/p4/validation-metrics.json)

[T03-P3 毫克级视觉计量](t03_precision/p3/README.md)验证 +5 和 +10 mg 迟发偏差、料面分辨率及密度标定失准。[五页报告](t03_precision/p3/output/pdf/T03-P3.pdf) · [18 个逐帧回放](t03_precision/p3/index.html) · [同帧测量对照](t03_precision/p3/matched.json)

[T03-P2.1 间歇给料与独立视觉](t03_precision/p2/README.md)验证空杯零点、出料控制和三路共偏故障。[五页报告](t03_precision/p2/output/pdf/T03-P2.pdf) · [19 个双画面回放](t03_precision/p2/index.html) · [追加验证](t03_precision/p2/zero-metrics.json)

[T03-P1 自适应精度报告](t03_precision/README.md)单独检验水样和惰性颗粒的分配与复核。[PDF](t03_precision/output/pdf/T03-P1.pdf) · [逐帧读表](t03_precision/index.html) · [冻结清单](t03_precision/freeze.json) · [配对结果](t03_precision/archive/test.csv.gz)

### 固液称量工作站

[工作站版本目录](t03_water/README.md)提供各版离线回放。研究假设和实施顺序见[T03 方案](../docs/t03/README.md)。

| 版本 | 目的 | 记录 |
|---|---|---|
| [V5.2 自动换头](t03_water/v5/README.md) | 甘油双头对照、干粉关阀直返与异常隔离 | [工作站](t03_water/v5/index.html) · [视频](t03_water/v5/transfer.mp4) · [故障测试](t03_water/v5/README.md#safety) |
| [v4 固液仿真](t03_water/v4/README.md) | 六种预设，EP 管或烧杯接收 | [交互工作站](t03_water/v4/index.html) · [视频](t03_water/v4/transfer.mp4) · [关节检查](t03_water/v4/kinematics.json) |
| [v3 双路复核](t03_water/v3/README.md) | 比较单路与双路判定 | [预案](t03_water/v3/PROTOCOL.md) · [开发](t03_water/v3/development.csv) · [冻结](t03_water/v3/freeze.json) · [验证](t03_water/v3/validation.csv) · [演示](t03_water/v3/examples.json) |
| [v2 超量回吸](t03_water/v2/README.md) | 检验取样延迟、称量偏置和余水处理 | [配对方案](t03_water/v2/PROTOCOL.md) · [回吸方案](t03_water/v2/WASTE.md) · [开发记录](t03_water/v2/runs.csv) |
| [v1 首轮演示](t03_water/README.md#v1) | 贯通取样、分配、补加和检测 | [演示记录](t03_water/record.json) · [轨迹](t03_water/traces.json) |

<a id="sorting"></a>

## T01 抓取与视觉分拣

- [抓稳判断](grip_check/README.md)记录夹指接触与抓取诊断。
- 公开开发依次为[首轮定位](t01_dev/README.md)、[第二轮青色区域筛选](t01_dev/2026-12-31-r2.md)、[第三轮白带识别](t01_dev/2026-12-31-r3.md)、[第四轮颜色与误选](t01_dev/2026-12-31-r4.md)和[第五轮单区域白带](t01_dev/2026-12-31-r5.md)。
- [第五轮交互对比](t01_dev/r5/index.html)和[复核说明](t01_dev/r5/REPLAY.md)分别保留主实验与补充实验。
- [第五轮补充 v1 独立验证](t01_validation/r5/README.md)在 18 个新开局上分六种条件复核。保留[遮挡失败回放](t01_validation/r5/occlude40-failure.gif)。
- [第三轮独立视觉验证](t01_validation/README.md)使用单独的[冻结方案](../validation/t01/README.md)，保留失败样本与[逐回合结果](t01_validation/2026-12-31-visual-v1/pairs.csv)。

<a id="observed"></a>

## M1 工作台物理验证

首版重力、支撑、夹持和释放诊断收录于 [2026-12-31-m1-physics.md](2026-12-31-m1-physics.md#observed)，对应[原始记录](2026-12-31-m1-physics.json)。

<a id="replay"></a>
<a id="limits"></a>

[复跑安装包检查](2026-12-31-m1-physics.md#replay) · [限制与来源](2026-12-31-m1-physics.md#limits) · [工作台操作](../docs/t01/README.md)

<a id="new"></a>

## 新实验怎样建档？

先从[任务清单](../TODO.md)确认要验证的问题。新版本沿用 `experiments/课题/版本/`。下面用示例目录演示，运行前替换课题和版本。既有实验不改名，日常复跑使用[本地输出目录](../results/README.md)。

```sh
.venv/bin/python scripts/init_workspace.py --experiment example/v1
```

1. 脚本在新目录生成 [PROTOCOL.md 预案](templates/PROTOCOL.md)和 [README.md 报告草稿](templates/REPORT.md)。目标已存在时停止，避免覆盖原件。初始化不会执行实验。
2. 运行前提交预案。把程序、配置和依赖版本记入清单。按研究轨道分开保存原始输出，保留失败，冻结后才进入独立评估。
3. 运行后填写报告，附可公开的结果、复核命令和来源。只将相应证据归档，更新本索引与[待办清单](../TODO.md)。隐藏种子与最终评估原始记录由独立评估者保管。
