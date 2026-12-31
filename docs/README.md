# LabBench-HL 文档目录

先看[图解总规划](plan/index.html)或[系统路线和任务证据](ROADMAP.md)，再按具体工作进入设计文档。实验结果只从[实验索引](../experiments/README.md)和原报告引用。待办与完成状态由[根目录清单](../TODO.md)维护。

[目录约定](#filing) · [正在做的事](../TODO.md) · [基础操作清单](OPERATIONS.md) · [任务指南](#tasks) · [规范与来源](#sources) · [返回项目首页](../README.md)

<a id="tasks"></a>

## 按任务查找

| 任务 | 设计与操作 | 实验记录 |
|---|---|---|
| 启发式学习（HL） | [Weng 的要求、已公开的解法与任务比较](HL_COMPARISON.md) | [T02 三组结果](../experiments/t02_hl/README.md) · [逐轮代码与反馈](../experiments/t02_hl/ROUNDS.md) |
| 单盒交接与最后的硬件迁移 | [模拟交接和迁移条件](transfer/README.md) · [同部件装配表](../library/assemblies/dry-v0.csv) | [主线 DH1 开发记录](HL_COMPARISON.md#evidence)，尚未实物迁移 |
| 部件、耗材、试剂瓶 | [STD-01 比选与验收](../library/standards/README.md) | [复核队列](../library/standards/review.csv)，尚无采购定型 |
| 设备与库存 | [接入和回执](integration/README.md) · [存储分区与布局](architecture/STORAGE.md) | 先用空盒与模拟设备验证 |
| 多层实验室 | [设计草案](architecture/README.md) · [原剖面图](architecture/index.html) · [暂用器材库](../library/README.md) | [三车接触回放](../experiments/multilevel/v2/index.html) · [干涉分析](../experiments/multilevel/v2/README.md) · [五层运动学原型](../experiments/multilevel/v1/index.html) · [原检查与局限](../experiments/multilevel/v1/README.md#checks) |
| 跨工位搬运、开合、混匀和检测 | [操作分类与调研依据](OPERATIONS.md) · [建议研究顺序](OPERATIONS.md#plan) | [后续仿真计划](../TODO.md#operations) |
| T03 自适应固液称量 | [调研与方案](t03/README.md) · [离线交互报告](t03/index.html) · [研究假设](t03/README.md#s07) | [工作站版本](../experiments/t03_water/README.md) · [精度与故障复核](../experiments/t03_precision/p4/README.md) |
| T01 抓取与分拣 | [工作台操作](t01/README.md) · [开发判据](BENCHMARK.md) · [验证协议](../validation/t01/README.md) | [第五轮独立验证摘要](HL_COMPARISON.md#evidence) · [第五轮开发](../experiments/t01_dev/2026-12-31-r5.md) · [第三轮视觉验证](../experiments/t01_validation/README.md) |
| 抓取、T02 对接与 T05 翻盖 | [机械专项](ROADMAP.md#contact) | 独立分支记录，尚未合并 |

<a id="filing"></a>

## 新内容放在哪里，哪些目录继续沿用？

现有代码、评估、策略和实验已分开。冻结清单、离线回放和复核命令依赖原路径，继续保留。新增目录只放能使用的规划或工作表。后续任务在立项时创建版本目录，避免空目录被理解为已实现。

| 内容 | 固定入口 | 版本与维护规则 |
|---|---|---|
| 全局范围与优先级 | [PROJECT_SPEC.md](PROJECT_SPEC.md)、[ROADMAP.md](ROADMAP.md)、[图解](plan/index.html)、[TODO.md](../TODO.md) | 改变优先级时同步首页和图解。版本沿用 Git 历史，原始委托放在 [sources/](sources/PROJECT_BRIEF.md) |
| 任务设计与系统接口 | [transfer/](transfer/README.md)、[integration/](integration/README.md)、[architecture/](architecture/STORAGE.md) | 独立任务沿用 t01、t03 的命名。立项后才建对应的 t02、t04–t08 目录。设备能力表按型号和固件版本分开 |
| 部件与具体装配 | [器材库](../library/README.md)、[standards/](../library/standards/README.md)、[assemblies/](../library/assemblies/dry-v0.csv) | 规格按版本保留。装配表按用途和修订号另存，引用器材版本、实测依据和适用范围。调度不从产品网页取实时参数 |
| 实验与复核 | [experiments/](../experiments/README.md#new)、[results/](../results/README.md) | 已有课题不改名。新课题使用 dry_handoff、device_handoff、dry_transfer 等可区分的组名和版本号。复核后才将公开证据归档 |
| 以后新增实现 | [公共接口](../labbench/api.py)、[研究分工](PROJECT_SPEC.md#architecture) | 模拟设备、真实后端和调度如需拆包，先独立评审接口与测试。策略、独立判分、验证和安全保护继续隔离 |

<a id="sources"></a>

## 规范与原始资料

- [PROJECT_SPEC.md](PROJECT_SPEC.md) 说明研究问题和职责分工。[ROADMAP.md](ROADMAP.md) 列出各阶段交付条件。
- [HARDWARE_SPEC.md](HARDWARE_SPEC.md) 记录单位、坐标、限位与实物授权要求。[AGENTS.md](../AGENTS.md) 约束实验和代码变更。
- [PROJECT_BRIEF.md](sources/PROJECT_BRIEF.md) 保留项目原始需求。[REFERENCES.md](REFERENCES.md) 记录参考项目和依赖核查。[T03 资料来源](t03/README.md#s11) 列出设备、论文、开源项目与原始截图。
