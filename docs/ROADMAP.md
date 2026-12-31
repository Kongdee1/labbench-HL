# LabBench-HL 路线图与阶段验收

截至 2026-12-31，当前优先推进 [T03 自适应固液称量与交付](t03/README.md)。[六周研究预案](t03/README.md#s10) 从固定接收端天平、烧杯和水的模拟交付开始。

M0 和 M1 交付可验证的工作台。在[偏心抓取诊断](../experiments/grip_check/README.md)之后，T01-dev-1 已提供[独立评分及回放](../benchmark/README.md)，并完成[第五轮开发搜索](../experiments/t01_dev/2026-12-31-r5.md)。正式评估前仍需独立评审和匹配预算的基线。后续阶段按验收结果推进，尚未承诺日历日期。

[当前待办](../TODO.md) · [阶段验收](#milestones) · [任务范围](#tasks) · [基础操作清单](OPERATIONS.md) · [接触分支](#contact) · [来源](#sources)

<a id="milestones"></a>

## 每个阶段由谁交付什么

| 阶段 | 负责人和交付物 | 进入下一阶段的条件 |
|---|---|---|
| M0 | 维护者交付原始需求、参考核查、接口和仓库结构 | 可沿文档定位实现、权限和限制 |
| M1 | 仿真维护者交付 T01 工作台 | 安装、窗口、相机和测试均可运行。同种子复现，抓放时有真实接触 |
| M2 | 评估维护者交付版本化 T01 评分器、回放夹具和数据隔离方案 | 独立审查位置、姿态、持续静止、释放、超时和违规规则。正确入槽、错槽、仅掠过、仍被夹持和越界用例均按预期判分 |
| M3 | 基线维护者与独立发现代理分开交付确定性基线和首轮程序 | 匹配开发预算，验证冻结、回归、失败记录和分布隔离。参考源码不得进入发现环境 |
| M4 以后 | 研究与硬件团队分阶段扩展技能和设备 | 先验证新任务与泛化分布，再独立审查实物安全及授权，单列实测报告 |

<a id="tasks"></a>

## 哪些任务已有实现

| 编号 | 任务 | 当前范围 |
|---|---|---|
| T01 | 抓取、分拣与放置 | [第三轮](../experiments/t01_validation/README.md)有独立视觉验证。[第五轮补充 v1](../experiments/t01_dev/r5/clean/selection.json)已冻结，仍需新样本验证 |
| T02 | 精密插入与对接 | [接触分支](#contact)已测试方销对接。主线尚未合入 |
| T03 | 自适应固液称量与交付 | [固定天平工作站](../experiments/t03_water/README.md)与[分配精度实验](../experiments/t03_precision/p4/README.md)分别验证。下一步统一交付判分，检验共同漂移 |
| T04 | 混合与搅拌 | 规划。先验证[往复与轨道振荡](OPERATIONS.md#mix)，再比较搅拌、摇摆和颠倒。分别评价轨迹、均匀程度和损失 |
| T05 | 铰接物体操作 | [接触分支](#contact)已进行首轮翻盖机构几何检查。旋盖单独设计，尚未完成控制验收。后续扩展到[门、抽屉与锁扣](OPERATIONS.md#handling) |
| T06 | 实验室重配置 | 规划。先为[跨区取放](OPERATIONS.md#handoff)定义工位位置和占用状态，再研究工具换装与重新标定 |
| T07 | 浓度构建 | 规划。按[每个容器或孔位](OPERATIONS.md#transfer)核对净交付量、混匀程度与最终浓度 |
| T08 | 自主实验 | 规划。用[模拟设备](OPERATIONS.md#instruments)验证接收、处理、检测、结果归属与中断恢复 |

跨区取放复用 T01 的抓放能力和 T06 的工位信息。先在独立仿真场景验证指定位置的放置和取回，再逐步增加 T02 入口对接、T05 开合和 T08 设备交接。各阶段分别验收，原 T01-dev-1 保持不变。见[近期任务分工](../TODO.md#operations)。

[五层三维原型](../experiments/multilevel/v1/README.md)已实现三车接力、取液及两类故障演示。多工位阶段按[多层实验室草案](architecture/README.md#study)比较两种取液方式和多头并行的影响。先验证空托盘跨层交接，再用虚拟水检查倾倒、断供和废液满时的停机与恢复。

<a id="contact"></a>

## 哪些机械研究保存在独立分支？

本地分支 `labbench/grip-dock-v1` 在提交 `2bfa7fa` 时有以下记录。专项按各自的工装和判据测试，不能与 T01 双件分拣或 T03 整站合并计分。此处仅索引研究进度，主线没有合并分支代码。

| 分支记录 | 当前证据 | 仍需核验 |
|---|---|---|
| v2 偏心抓取与方销对接 | 公开仿真分别完成 320/320 和 318/320 | 贴壁失败和连续缺图时的动作 |
| v3 空管与孔板 | 6 种空件各 13 个仿真场景完成取放 | 夹持力实测、接触模型与步长敏感性 |
| v4 开合盖方案 | 共用定位板，两种工具换装，首轮几何检查已归档 | 工具避让、保护面和安装误差。尚无实机结论 |

在包含该分支的本地仓库中可用以下命令读取对应版本，无需切换工作区。只持有主线的副本可能没有这些 Git 对象。

```sh
git show 2bfa7fa:experiments/contact/v2/README.md
git show 2bfa7fa:experiments/contact/v3/README.md
git show 2bfa7fa:experiments/contact/v4/DESIGN.md
git show 2bfa7fa:experiments/contact/v4/history/rev1.json
```

<a id="sources"></a>

## 来源与版本说明

[PROJECT_BRIEF.md 第 5、13、14 节](sources/PROJECT_BRIEF.md) 指定 M0、M1 和任务清单。M2 起的拆分为本次建议，须在开发前确定具体预算和协议。见 [BENCHMARK.md](BENCHMARK.md)。后续操作分类的标准和仪器资料见 [OPERATIONS.md](OPERATIONS.md#sources)。
