# LabBench-HL 文档目录

从[一次完整交付](../README.md#watch)可以看到取放、对接和称量的关系。这里收录各项研究设计、接口约定和原始资料。各轮运行数据与验收结论见[实验索引](../experiments/README.md)。

[正在做的事](../TODO.md) · [基础操作清单](OPERATIONS.md) · [任务指南](#tasks) · [规范与来源](#sources) · [返回项目首页](../README.md)

<a id="tasks"></a>

## 按任务查找

| 任务 | 设计与操作 | 实验记录 |
|---|---|---|
| 多层实验室 | [设计草案](architecture/README.md) · [原剖面图](architecture/index.html) · [暂用器材库](../library/README.md) | [三车接触回放](../experiments/multilevel/v2/index.html) · [干涉分析](../experiments/multilevel/v2/README.md) · [五层运动学原型](../experiments/multilevel/v1/index.html) · [原检查与局限](../experiments/multilevel/v1/README.md#checks) |
| 跨工位搬运、开合、混匀和检测 | [操作分类与调研依据](OPERATIONS.md) · [建议研究顺序](OPERATIONS.md#plan) | [后续仿真计划](../TODO.md#operations) |
| T03 自适应固液称量 | [调研与方案](t03/README.md) · [离线交互报告](t03/index.html) · [研究假设](t03/README.md#s07) | [工作站版本](../experiments/t03_water/README.md) · [精度与故障复核](../experiments/t03_precision/p4/README.md) |
| T01 抓取与分拣 | [工作台操作](t01/README.md) · [开发判据](BENCHMARK.md) · [验证协议](../validation/t01/README.md) | [第五轮开发](../experiments/t01_dev/2026-12-31-r5.md) · [第三轮视觉验证](../experiments/t01_validation/README.md) |
| 抓取、T02 对接与 T05 翻盖 | [机械专项](ROADMAP.md#contact) | 独立分支记录，尚未合并 |

<a id="sources"></a>

## 规范与原始资料

- [PROJECT_SPEC.md](PROJECT_SPEC.md) 说明研究问题和职责分工。[ROADMAP.md](ROADMAP.md) 列出各阶段交付条件。
- [HARDWARE_SPEC.md](HARDWARE_SPEC.md) 记录单位、坐标、限位与实物授权要求。[AGENTS.md](../AGENTS.md) 约束实验和代码变更。
- [PROJECT_BRIEF.md](sources/PROJECT_BRIEF.md) 保留项目原始需求。[REFERENCES.md](REFERENCES.md) 记录参考项目和依赖核查。[T03 资料来源](t03/README.md#s11) 列出设备、论文、开源项目与原始截图。
