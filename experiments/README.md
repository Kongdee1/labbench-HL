# LabBench-HL 实验与回放索引

[PCR01 v6 工装定位与连续开合](pcr/v6/index.html)可逐帧检查基准移位、磨损、驱动及卡轨接触。[配对与独立验证](pcr/v6/README.md) · [冻结结果](pcr/v6/validation/report.json)

[PCR01 v5 夹爪强度与反馈延迟](pcr/v5/index.html)可切换两种截面和两版模型，逐轮查看接触、横向位移和停机位置。[结论与复测](pcr/v5/README.md) · [冻结结果](pcr/v5/validation/report.json)

[PCR01 v4 锁止与夹爪变形](pcr/v4/index.html)可切换 v3、原圆头、背筋，查看扣边承力、缺件拦截及卸载复位。[同单报告](pcr/v4/README.md) · [测试记录](pcr/v4/validation/report.json)

[PCR01 v3 满架与多用途夹爪](pcr/v3/index.html)可逐帧检查管套进退、固定凸起撬盖、按键和提环。[测试报告](pcr/v3/README.md) · [与 v2 同单对比](pcr/v3/validation/comparison.csv) · [载荷与故障](pcr/v3/validation/probes.csv)

[PCR01 v2 单管接触回放](pcr/v2/index.html)将 EP 和 PCR 空管的抓放、定位和开合接入整室时钟。[仿真报告](pcr/v2/README.md) · [与 v1 配对](pcr/v2/validation/comparison.csv) · [子步监测复测](pcr/v2/substeps/validation/probes.csv) · [逐次动作](pcr/v2/validation/actions.csv)

[PCR01 四管教学实验](pcr/v1/index.html)将冷冻领料、分装、配液、设备交接与读胶接入三车整室时钟。[动作清单](pcr/v1/actions.csv) · [试验报告](pcr/v1/README.md) · [工单明细](pcr/v1/validation/summary.csv) · [体积账](pcr/v1/validation/transfers.csv)

[MO4 整室联调](mobile_order/v4/index.html)在一个 2 ms 时钟内驱动三车、三臂和主备读数位。[试验报告](mobile_order/v4/README.md)分开列出 60 组 MO3 路线、544 批 H3 工单和 24 组整盒交接。[预登记](mobile_order/v4/PROTOCOL.md) · [逐组记录](mobile_order/v4/validation/comparisons.csv)

[MO3 三车三维回放](mobile_order/v3/index.html)对比逐车放行与按扫掠空间放行。[接触与耗材](mobile_order/v3/README.md)列出临时停车、持续阻塞和跨单换盒结果。[H3 备用位](device_handoff/v3/README.md)核对 115 张原受阻单。[MO3.1 体积复核](mobile_order/v3_1/README.md)保留 C3。

[MO2 三维移动工作台](mobile_order/v2/index.html)接入腕部 RGB 图像、连续接触、设备重启、取退枪头和数字体积学习。[整室报告](mobile_order/v2/README.md)保留体积回退结果。[H2 共享仪器](device_handoff/v2/README.md)与 H1 逐单比较，可[按批次回放争用与阻塞](mobile_order/v2/index.html#queue)。

[H1 数字色标整单](device_handoff/v1/README.md)复用 C3 动作，接入本地模拟参考表和八区读数台。可[逐步回放](device_handoff/v1/index.html)、[下载 576 张验证单](device_handoff/v1/validation/orders.csv)或[重跑实验](device_handoff/v1/README.md#run)。

[C3 逐项优化](capabilities/v3/README.md)补充 95 项输入检查和 2 项评估记录核查，复测工具切换、排程、停靠和数字体积误差。用 `python3 -m experiments.capabilities.v3` 执行示例。可查[逐项拦截](capabilities/v3/validation/actions.csv)、[配对变化](capabilities/v3/paired.csv)和[分档误差](capabilities/v3/validation/volumes.csv)。

[C2 五类连续工单](capabilities/v2/README.md)覆盖 97 个编号。运行 `python3 -m experiments.capabilities.v2` 执行五张示例单。可查[逐项执行与拦截](capabilities/v2/coverage.csv)、[观测统计](capabilities/v2/measurements.csv)、[四档体积误差](capabilities/v2/volumes.csv)和[额外接触复核](capabilities/v2/README.md#contact)。

[C1 工作能力逐项试验](capabilities/v1/README.md)覆盖原表 97 个编号。可查[参数与分布](capabilities/v1/parameters.csv)、[20 项机构复核](capabilities/v1/compatibility.csv)和[三类串联工单](capabilities/v1/README.md#jobs)。在仓库根目录运行 `python3 -m experiments.capabilities` 列出可回放的动作。

[MO1 空件编排](mobile_order/v1/README.md)比较单纯增加重试与改写决策逻辑。可查[逐步回放与能力表](../docs/capabilities/index.html)、[体积校准接口示例](../docs/t03/VOLUME.md#example)及[英文复现说明](mobile_order/v1/REPRODUCE.md)。

[阶段总报告与下一轮计划](../docs/status/README.md)统一列出 P0–P2 的能力边界、工单和未完成项。运行 `.venv/bin/python -m experiments.status` 可复核归档。

本目录归档可复核的实验方案、数据和报告。[任务进度表](../docs/ROADMAP.md#scores)汇总各项学习与仿真验收结果。开发、验证和演示记录分开阅读，日常运行输出留在 [results](../results/README.md)。

[P2 三项联调](p2/v1/README.md)归档部件装配、停机恢复、跨站防碰撞的三版开发程序与独立验证。可查看[整单台账](p2/v1/orders.csv)和[路径图](p2/v1/routes.svg)。

[P1 三项联调](p1/v1/README.md)包含称量复核、门屉与翻盖、工作台重排的开发对照和 796 例验证。[工单台账](p1/v1/orders.csv)按结单和停机分别归档。

[P0 三站联调](p0/v1/README.md)归档启发式改写、初次验证与未通过项。[自组龙门对比](p0/diy/README.md)包含第二批独立验证、工单台账与复核命令。

[共用零部件 bench-v1](standard_parts/v1/README.md)提供统一开发入口、逐项换件复测、失败案例和下一批实验室任务。

[单盒往返](#handling) · [机械专项](#contact) · [多层实验室](#multi) · [当前待办](../TODO.md) · [新建实验](#new) · [T03 称量](#water) · [T01 分拣](#sorting) · [M1 物理验证](#observed) · [项目首页](../README.md)

<a id="handling"></a>

## 单盒往返与异常拒绝

| 分项与版本 | 阶段 | 预案或依据 | 报告与记录 | 失败或限制 |
|---|---|---|---|---|
| DH1 单盒交接 v1 | 冻结验证 | [接口](dry_handoff/v1/TASK.md) · [预案](dry_handoff/v1/PROTOCOL.md) · [装配](../library/assemblies/dry-v1.md) | [选优](dry_handoff/v1/SELECTION.md) · [首轮](dry_handoff/v1/summary.csv) · [复验方案](dry_handoff/v1/vision/PROTOCOL.md) · [报告](dry_handoff/v1/README.md) · [回放](dry_handoff/v1/vision/return.mp4) · [第二轮](dry_handoff/v1/vision/summary.csv) · [配对](dry_handoff/v1/vision/paired.csv) | h1 视觉组四次误拒，[对照补测](dry_handoff/v1/CONTROLS.md)单列 |

<a id="contact"></a>

## 抓取、对接与末端机械专项

原件来自 [labbench/grip-dock-v1 的 5876f38](https://github.com/Kongdee1/labbench-HL/tree/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact)。在 main 可直接打开所有版本。各版工装和验收范围见[任务表](../docs/ROADMAP.md#contact)。

| 分项与版本 | 阶段 | 预案或依据 | 报告与记录 | 失败或限制 |
|---|---|---|---|---|
| T01-G、T02-D v1 | 冻结验证 | [验收标准](contact/STANDARD.md) · [项目核查](contact/REFERENCES.md) | [原版报告](contact/README.md) · [抓取](contact/grip/README.md) · [对接](contact/dock/README.md) | 偏心丢帧仍有掉落 |
| T01-G 抓取 v2 | 冻结验证 | [预案](contact/v2/PROTOCOL.md#grip) | [报告](contact/v2/grip/README.md) · [视频](contact/v2/grip/demo.mp4) · [逐次结果](contact/v2/grip/validation/scores.csv) | 连续缺图停止 |
| T02-D 对接 v2 | 冻结验证 | [预案](contact/v2/PROTOCOL.md#dock) | [报告](contact/v2/dock/README.md) · [视频](contact/v2/dock/demo.mp4) · [逐次结果](contact/v2/dock/validation/scores.csv) | 两次贴壁失败 |
| 空件取放 v3 | 机械核验 | [核验方案](contact/v3/PLAN.md) | [报告](contact/v3/README.md) · [六路回放](contact/v3/demo.mp4) · [测量表](contact/v3/measurements.csv) | 夹持力待实测 |
| 换装工具 v4 | 几何检查 | [结构选型](contact/v4/DESIGN.md) | [报告](contact/v4/README.md) · [预览](contact/v4/index.html) · [装配包](contact/v4/labbench-v4-step.zip) · [动作](contact/v4/actions.csv) | 待验真实螺纹、密封 |
| 单片撬头 v5 | 几何检查 | [几何记录](contact/v5/clearance.json) | [报告](contact/v5/README.md) · [预览](contact/v5/index.html) · [撬头](contact/v5/blade.step) · [装配包](contact/v5/labbench-v5-step.zip) | 定位偏差可能使接触丢失 |
| T05 翻盖 v6 | 开发 | [开发记录](contact/v6/review.json) | [报告](contact/v6/README.md) · [回放](contact/v6/index.html) | 载荷停止、松开回弹 |
| T05 回扣 v7 | 开发 | [逐次记录](contact/v7/cycles.csv) | [报告](contact/v7/README.md) · [回放](contact/v7/index.html) · [管架](contact/v7/rack.step) · [弹片](contact/v7/leaf.step) | 寿命与密封未验 |

<a id="multi"></a>

## 多层实验室原型

| 分项与版本 | 阶段 | 预案或依据 | 报告与记录 | 失败或限制 |
|---|---|---|---|---|
| [方案 B 单臂工作岛 v2](multilevel/island_v2/index.html) | 开发 | [接触预案](multilevel/island_v2/PROTOCOL.md) | [同单对比](multilevel/island_v2/README.md) · [逐单数据](multilevel/island_v2/comparison.csv) | 60 条接触仿真通过，侧隙、邻瓶与制动待核 |
| [方案 B 单臂工作岛 v1](multilevel/island_v1/index.html) | 开发 | [同单预案](multilevel/island_v1/PROTOCOL.md) | [与三车 v3 对照](multilevel/island_v1/README.md) · [逐单数据](multilevel/island_v1/comparison.csv) | 低摩擦大瓶失抓，整机接触待验 |
| [三车结构改版 v3](multilevel/v3/index.html) | 开发 | [配对预案](multilevel/v3/PROTOCOL.md) | [配对报告](multilevel/v3/README.md) · [逐组数据](multilevel/v3/comparison.csv) | 侧推后落座仍有接触 |
| [三车接触回放 v2](multilevel/v2/index.html) | 开发 | [预案](multilevel/v2/PROTOCOL.md) | [检查报告](multilevel/v2/README.md) · [63 条记录](multilevel/v2/checks.json) | [五项装配及稳定性问题](../library/review-v2.json) |
| [五层三维仿真 v1](multilevel/v1/index.html) | 演示 | [暂用器材库](../library/README.md) | [运动学验证](multilevel/v1/README.md#checks) | 未验接触动力学 |

<a id="water"></a>

## T03 称量与分配

| 分项与版本 | 阶段 | 预案或依据 | 报告与记录 | 失败或限制 |
|---|---|---|---|---|
| [P4、P4.1 双标准与颗粒复核](t03_precision/p4/README.md) | 冻结验证 | [P4](t03_precision/p4/PROTOCOL.md) · [追加](t03_precision/p4/VERIFY.md) | [报告](t03_precision/p4/output/pdf/T03-P4.pdf) · [42 个回放](t03_precision/p4/index.html) · [验证记录](t03_precision/p4/validation-metrics.json) | 双参考共同漂移 |
| [P3 毫克级视觉计量](t03_precision/p3/README.md) | 冻结验证 | [预案](t03_precision/p3/PROTOCOL.md) | [报告](t03_precision/p3/output/pdf/T03-P3.pdf) · [18 个回放](t03_precision/p3/index.html) · [同帧对照](t03_precision/p3/matched.json) | 密度标定失准 |
| [P2、P2.1 间歇给料与独立视觉](t03_precision/p2/README.md) | 冻结验证 | [P2](t03_precision/p2/PROTOCOL.md) · [追加](t03_precision/p2/ZERO.md) | [报告](t03_precision/p2/output/pdf/T03-P2.pdf) · [19 个回放](t03_precision/p2/index.html) · [追加验证](t03_precision/p2/zero-metrics.json) | 迟发小偏差漏检 |
| [P1 自适应精度](t03_precision/README.md) | 冻结验证 | [预案](t03_precision/PROTOCOL.md) | [报告](t03_precision/output/pdf/T03-P1.pdf) · [逐帧读表](t03_precision/index.html) · [冻结清单](t03_precision/freeze.json) · [配对结果](t03_precision/archive/test.csv.gz) | 间歇颗粒组未过线 |

### 固液称量工作站

[工作站版本目录](t03_water/README.md)提供各版离线回放。研究假设和实施顺序见[T03 方案](../docs/t03/README.md)。

| 分项与版本 | 阶段 | 预案或依据 | 报告与记录 | 失败或限制 |
|---|---|---|---|---|
| [V5.2 自动换头](t03_water/v5/README.md) | 开发 | [双头对照](t03_water/v5/README.md#results) | [工作站](t03_water/v5/index.html) · [视频](t03_water/v5/transfer.mp4) · [故障测试](t03_water/v5/README.md#safety) | 补加低于标称范围 |
| [v4 固液仿真](t03_water/v4/README.md) | 演示 | [六种预设](t03_water/v4/README.md#checks) | [工作站](t03_water/v4/index.html) · [视频](t03_water/v4/transfer.mp4) · [关节检查](t03_water/v4/kinematics.json) | 未验整站接触 |
| [v3 双路复核](t03_water/v3/README.md) | 冻结验证 | [预案](t03_water/v3/PROTOCOL.md) | [开发](t03_water/v3/development.csv) · [冻结](t03_water/v3/freeze.json) · [验证](t03_water/v3/validation.csv) · [演示](t03_water/v3/examples.json) | 两秤同偏误放行 |
| [v2 超量回吸](t03_water/v2/README.md) | 开发 | [配对](t03_water/v2/PROTOCOL.md) · [回吸](t03_water/v2/WASTE.md) | [开发记录](t03_water/v2/runs.csv) | 单秤偏置 |
| [v1 首轮演示](t03_water/README.md#v1) | 演示 | [取样与补加](t03_water/README.md#v1) | [演示记录](t03_water/record.json) · [轨迹](t03_water/traces.json) | 无整站验收 |

<a id="sorting"></a>

## T01 抓取与视觉分拣

| 分项与版本 | 阶段 | 预案或依据 | 报告与记录 | 失败或限制 |
|---|---|---|---|---|
| [R5 补充 v1](t01_validation/r5/README.md) | 冻结验证 | [预案](../validation/t01_r5/README.md) | [分组结果](t01_validation/r5/summary.csv) · [遮挡失败回放](t01_validation/r5/occlude40-failure.gif) | 18 个开局，遮挡时一次超时 |
| [R3 独立视觉验证](t01_validation/README.md) | 冻结验证 | [冻结方案](../validation/t01/README.md) | [逐回合结果](t01_validation/2026-12-31-visual-v1/pairs.csv) | 强低对比度和同色标记 |
| R1–R5 视觉分拣 | 开发 | [开发判据](../docs/BENCHMARK.md) | [定位](t01_dev/README.md) · [青色筛选](t01_dev/2026-12-31-r2.md) · [白带](t01_dev/2026-12-31-r3.md) · [误选](t01_dev/2026-12-31-r4.md) · [单区域白带](t01_dev/2026-12-31-r5.md) · [回放](t01_dev/r5/index.html) | [主实验与补充实验分开](t01_dev/r5/REPLAY.md) |
| [抓稳判断](grip_check/README.md) | 调试 | [预案](grip_check/PROTOCOL.md) | [试提结果](grip_check/README.md#results) | 不计正式分拣分数 |

<a id="observed"></a>

## M1 工作台物理验证

首版重力、支撑、夹持和释放诊断收录于 [2026-12-31-m1-physics.md](2026-12-31-m1-physics.md#observed)，对应[原始记录](2026-12-31-m1-physics.json)。

<a id="replay"></a>
<a id="limits"></a>

[复跑安装包检查](2026-12-31-m1-physics.md#replay) · [限制与来源](2026-12-31-m1-physics.md#limits) · [工作台操作](../docs/t01/README.md)

<a id="new"></a>

## 新实验怎样建档？

先按[目录与更新规则](../docs/README.md#filing)确认课题、任务编号和负责人。新版本沿用 `experiments/课题/版本/`。下面用示例目录演示，运行前替换课题和版本。既有实验不改名，日常复跑使用[本地输出目录](../results/README.md)。

```sh
.venv/bin/python scripts/init_workspace.py --experiment example/v1
```

1. 脚本在新目录生成 [PROTOCOL.md 预案](templates/PROTOCOL.md)和 [README.md 报告草稿](templates/REPORT.md)。目标已存在时停止，避免覆盖原件。初始化不会执行实验。
2. 运行前提交预案。把程序、配置和依赖版本记入清单。按研究轨道分开保存原始输出，保留失败，冻结后才进入独立评估。
3. 运行后填写报告，附可公开的结果、复核命令和来源。只将相应证据归档，按“分项与版本、阶段、预案、结果、失败或限制”的顺序更新本索引，同步[任务进度表](../docs/ROADMAP.md#scores)与[待办清单](../TODO.md)。隐藏种子与最终评估原始记录由独立评估者保管。
