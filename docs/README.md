# LabBench-HL 文档目录

[PCR01 v6 工装定位与连续开合](../experiments/pcr/v6/index.html) · [独立整批验证](../experiments/pcr/v6/README.md) · [暂用件冲突](../library/review-pcr-v6.json)

[PCR01 v5 夹爪强度与反馈延迟](../experiments/pcr/v5/index.html) · [材料筛查与干涉复测](../experiments/pcr/v5/README.md) · [装配冲突](../library/review-pcr-v5.json)

[PCR01 v4 侧滑锁止与夹爪变形](../experiments/pcr/v4/index.html) · [三版对照与受力](../experiments/pcr/v4/README.md) · [装配冲突](../library/review-pcr-v4.json)

[PCR01 v3 满架与多用途夹爪](../experiments/pcr/v3/index.html) · [结构沿革、载荷与同单对比](../experiments/pcr/v3/README.md) · [暂用件冲突](../library/review-pcr-v3.json)

[PCR01 v2 单管接触回放](../experiments/pcr/v2/index.html) · [两种管的动作判据与同单结果](../experiments/pcr/v2/README.md) · [偏位故障四次读数](../experiments/pcr/v2/validation/incident.csv) · [新增冲突](../library/review-pcr-v2.json)

[PCR01 四管教学实验仿真](../experiments/pcr/v1/index.html) · [试剂、动作与验证](../experiments/pcr/v1/README.md) · [工作能力映射](../experiments/pcr/v1/actions.csv) · [暂用件冲突](../library/review-pcr-v1.json)

[MO4 整室三维联调](../experiments/mobile_order/v4/index.html) · [同单对照与故障恢复](../experiments/mobile_order/v4/README.md) · [暂用件冲突](../library/review-mobile-v4.json)

[三车通道与故障改派回放](../experiments/mobile_order/v3/index.html) · [MO3 接触与耗材](../experiments/mobile_order/v3/README.md) · [H3 备用位对照](../experiments/device_handoff/v3/README.md) · [MO3.1 计量复核](../experiments/mobile_order/v3_1/README.md)

[移动工作台三维仿真](../experiments/mobile_order/v2/index.html) · [腕部原帧与体积学习](../experiments/mobile_order/v2/README.md) · [H2 并发调度对照](../experiments/device_handoff/v2/README.md)

[H1 整单仿真与逐步回放](../experiments/device_handoff/v1/index.html) · [实验报告](../experiments/device_handoff/v1/README.md) · [模拟设备能力表](integration/mobile/H1.md)

**[97 项能力与工单回放](capabilities/index.html) · [按动作查验收要求](capabilities/README.md) · [C3 逐项复测](../experiments/capabilities/v3/README.md) · [97 项对照](../experiments/capabilities/v3/validation/actions.csv) · [回退明细](../experiments/capabilities/v3/paired.csv)**

**[C2 连续工单](../experiments/capabilities/v2/README.md) · [逐项执行](../experiments/capabilities/v2/coverage.csv) · [观测分布](../experiments/capabilities/v2/measurements.csv) · [C1 试验与限制](../experiments/capabilities/v1/README.md) · [C1 单项参数](../experiments/capabilities/v1/parameters.csv) · [移液体积与校准](t03/VOLUME.md) · [参与翁家翌的 HL 社区](participation/README.md)**

**[全自动化实验室总图](architecture/mobile/index.html) · [移动工作台和整室规划](architecture/mobile/README.md) · [耗材与移液](t03/MOBILE.md) · [外部结果接口](integration/mobile/README.md)**

[阶段总报告与下一轮计划](status/README.md)统一列出 P0–P2 的能力边界、工单和未完成项。运行 `.venv/bin/python -m experiments.status` 可复核归档。

查验收结论看[任务进度表](ROADMAP.md#scores)，查原始证据看[实验索引](../experiments/README.md)，查下一步和责任人看[待办清单](../TODO.md)。[图解总规划](plan/index.html)说明系统如何分阶段扩展。

[HL 选题与对照方案](HL_COMPARISON.md) · [目录约定](#filing) · [正在做的事](../TODO.md) · [基础操作清单](OPERATIONS.md) · [任务指南](#tasks) · [规范与来源](#sources) · [返回项目首页](../README.md)

<a id="tasks"></a>

## 按任务查找

| 任务 | 设计与操作 | 实验记录 |
|---|---|---|
| 空件跨站自动编排 | [能力表 CSV](capabilities/actions.csv) · [工单目标](../experiments/mobile_order/order.json) | [MO1 冻结验证](../experiments/mobile_order/v1/README.md) · [英文复现说明](../experiments/mobile_order/v1/REPRODUCE.md) |
| 移动工作台与整室 | [分区、视觉与路线](architecture/mobile/README.md) · [交互图](architecture/mobile/index.html) | [验证范围](architecture/mobile/README.md#evidence) · [下一轮优先级](architecture/mobile/README.md#next) |
| 首台样机与启发式学习 | [选择理由与三组对照](transfer/README.md) · [同部件装配表](../library/assemblies/dry-v0.csv) · [仿真装配](../library/assemblies/dry-v1.md) | [DH1 往返预案](../experiments/dry_handoff/v1/PROTOCOL.md) · [复验报告](../experiments/dry_handoff/v1/README.md#results) · [验收待办](../TODO.md#first) |
| 部件、耗材、试剂瓶 | [STD-01 比选与验收](../library/standards/README.md) | [复核队列](../library/standards/review.csv)，尚无采购定型 |
| 设备与库存 | [接入和回执](integration/README.md) · [存储分区与布局](architecture/STORAGE.md) · [布局选型与案例](architecture/LAYOUT.md) | [三种摆法、拣选与工时估算](architecture/layout.html)，待用空件验证 |
| 单臂工作岛 v2 | [整机接触与三方案回放](../experiments/multilevel/island_v2/index.html) · [暂用装配](../library/assemblies/island-b-v2.json) | [同单对比与干涉复核](../experiments/multilevel/island_v2/README.md) · [规格冲突](../library/review-island-b-v2.json) |
| 单臂工作岛 v1 | [方案 B 三维回放与三车对比](../experiments/multilevel/island_v1/index.html) · [暂用装配](../library/assemblies/island-b-v1.json) | [15 单对照报告](../experiments/multilevel/island_v1/README.md) · [冲突与待核项](../library/review-island-b-v1.json) |
| 多层实验室 | [设计草案](architecture/README.md) · [原剖面图](architecture/index.html) · [暂用器材库](../library/README.md) | [v3 三车对照](../experiments/multilevel/v3/index.html) · [复测报告](../experiments/multilevel/v3/README.md) · [v2 接触回放](../experiments/multilevel/v2/index.html) · [干涉分析](../experiments/multilevel/v2/README.md) · [五层运动学原型](../experiments/multilevel/v1/index.html) · [原检查与局限](../experiments/multilevel/v1/README.md#checks) |
| 跨工位搬运、开合、混匀和检测 | [操作分类与调研依据](OPERATIONS.md) · [建议研究顺序](OPERATIONS.md#plan) | [后续仿真计划](../TODO.md#operations) |
| T03 自适应固液称量 | [调研与方案](t03/README.md) · [离线交互报告](t03/index.html) · [研究假设](t03/README.md#s07) | [工作站版本](../experiments/t03_water/README.md) · [精度与故障复核](../experiments/t03_precision/p4/README.md) |
| T01 抓取与分拣 | [工作台操作](t01/README.md) · [开发判据](BENCHMARK.md) · [验证协议](../validation/t01/README.md) | [第五轮独立验证](../experiments/t01_validation/r5/README.md) · [第五轮开发](../experiments/t01_dev/2026-12-31-r5.md) · [第三轮视觉验证](../experiments/t01_validation/README.md) |
| T01-G 偏心抓取 | [抓取标准](../experiments/contact/v2/PROTOCOL.md#grip) · [项目核查](../experiments/contact/REFERENCES.md) | [抓取验证](../experiments/contact/v2/grip/README.md) |
| T02-D 方销对接 | [对接标准](../experiments/contact/v2/PROTOCOL.md#dock) · [学习对照](HL_COMPARISON.md#study) | [对接验证](../experiments/contact/v2/dock/README.md) |
| 空管与孔板 | [设备与尺寸](../experiments/contact/v3/README.md#rig) · [机械核验方案](../experiments/contact/v3/PLAN.md) | [步长检查](../experiments/contact/v3/README.md#checks) · [取放回放](../experiments/contact/v3/demo.mp4) |
| T05 翻盖及末端工具 | [末端选型](../experiments/contact/v4/DESIGN.md) · [机械版本](ROADMAP.md#contact) | [开合回放](../experiments/contact/v7/index.html) · [结构与动作归档](../experiments/README.md#contact) |

<a id="filing"></a>

## 新内容放在哪里，哪些目录继续沿用？

**同一分项沿用同一课题目录，每轮另建版本。** 目录用小写英文和下划线，版本沿用课题惯例，如 `t01_validation/r5`、`t03_precision/p4`、`dry_handoff/v1`。已有路径、冻结文件、历史报告和回放全部保留。立项后再建目录。

1. **立项时**，课题负责人用[初始化命令](../experiments/README.md#new)创建 `experiments/<课题>/<版本>/`。先提交 `PROTOCOL.md`，写清任务编号、分项、预算、判据和负责角色。跨任务研究写明关联编号。
2. **运行时**，开发者把临时输出放在 `results/<阶段>/<运行名>/`。基线、开发和验证分开。评估者验证前核对冻结清单与哈希。最终评估原始记录留在受控位置。
3. **复核后**，负责人在该版 `README.md` 链接预案、冻结清单、分组数据和失败记录。更新[实验索引](../experiments/README.md)、[任务表](ROADMAP.md#tasks)和[待办](../TODO.md)。跨分支证据用固定提交链接，未提交材料标明本地草稿。
4. **登记结论时**，分别写阶段和验收范围。阶段用方案、开发、冻结验证或最终评估。每个门槛写通过、未通过、未设门槛或待核。仅开发演示、机械检查和实物记录各自单列。

| 内容 | 固定入口 | 版本与维护规则 |
|---|---|---|
| 全局范围与优先级 | [PROJECT_SPEC.md](PROJECT_SPEC.md)、[ROADMAP.md](ROADMAP.md)、[图解](plan/index.html)、[TODO.md](../TODO.md) | 改变优先级时同步首页和图解。版本沿用 Git 历史，原始委托放在 [sources/](sources/PROJECT_BRIEF.md) |
| 任务设计与系统接口 | [transfer/](transfer/README.md)、[integration/](integration/README.md)、[整室规划](architecture/mobile/README.md)、[仓储](architecture/STORAGE.md) | 独立任务沿用 t01、t03 的命名。立项后才建对应的 t02、t04–t08 目录。设备能力表按型号和固件版本分开 |
| 部件与具体装配 | [器材库](../library/README.md)、[standards/](../library/standards/README.md)、[assemblies/](../library/assemblies/dry-v0.csv) | 规格按版本保留。装配表按用途和修订号另存，引用器材版本、实测依据和适用范围。调度不从产品网页取实时参数 |
| 实验与复核 | [experiments/](../experiments/README.md#new)、[results/](../results/README.md) | 已有课题不改名。新课题使用 dry_handoff、device_handoff、dry_transfer 等可区分的组名和版本号。复核后才将公开证据归档 |
| 以后新增实现 | [公共接口](../labbench/api.py)、[研究分工](PROJECT_SPEC.md#architecture) | 模拟设备、真实后端和调度如需拆包，先独立评审接口与测试。策略、独立判分、验证和安全保护继续隔离 |

<a id="sources"></a>

## 规范与原始资料

- [PROJECT_SPEC.md](PROJECT_SPEC.md) 说明研究问题和职责分工。[ROADMAP.md](ROADMAP.md) 列出各阶段交付条件。
- [HARDWARE_SPEC.md](HARDWARE_SPEC.md) 记录单位、坐标、限位与实物授权要求。[AGENTS.md](../AGENTS.md) 约束实验和代码变更。
- [PROJECT_BRIEF.md](sources/PROJECT_BRIEF.md) 保留项目原始需求。[REFERENCES.md](REFERENCES.md) 记录参考项目和依赖核查。[T03 资料来源](t03/README.md#s11) 列出设备、论文、开源项目与原始截图。
