# LabBench-HL 路线图与阶段验收

[T01-G 与 T02-D](../experiments/contact/v2/README.md) 已分别通过 v2 仿真主验证。下一轮验证有效图像出现定位偏差时的滑落风险，并检查对接判定对接触求解精度的敏感性。独立称量方向继续保留 [T03 自适应固液称量与交付](t03/README.md)。[六周研究预案](t03/README.md#s10) 从固定接收端天平、烧杯和水的模拟交付开始。

[v4 多功能末端结构评审](../experiments/contact/v4/README.md)采用侧钩翻盖和浮动旋盖两个换装头。[三维预览](../experiments/contact/v4/index.html) · [六套 STEP](../experiments/contact/v4/labbench-v4-step.zip) · [动作清单](../experiments/contact/v4/actions.csv)

[v3 空管和孔板](../experiments/contact/v3/README.md)完成了机械与步长检查。下一个实物标定对象是空的 1.5 mL EP 管。实物执行仍需单独授权。

M0 和 M1 交付可验证的工作台。在[偏心抓取诊断](../experiments/grip_check/README.md)之后，T01-dev-1 已提供[独立评分及回放](../benchmark/README.md)，并启动[公开开发搜索](../discovery/README.md)。正式评估前仍需独立评审和匹配预算的基线。后续阶段按验收结果推进，尚未承诺日历日期。

[阶段验收](#milestones) · [任务范围](#tasks) · [来源](#sources)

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
| T01 | 抓取、分拣与放置 | 已完成开发搜索与[独立视觉验证](../experiments/t01_validation/README.md)，尚未做最终评估 |
| T02 | 精密插入与对接 | [方销对接](../experiments/contact/v2/dock/README.md)已验证角度、公差和测量误差，联合条件通过 63/64 |
| T03 | 自适应固液称量与交付 | [双路称量仿真](../experiments/t03_water/v3/README.md)可拦截已测单路偏置。两路同向偏高仍会误判，下一步验证独立液位参照 |
| T04 | 混合与搅拌 | 规划 |
| T05 | 铰接物体操作 | 规划 |
| T06 | 实验室重配置 | 规划 |
| T07 | 浓度构建 | 规划 |
| T08 | 自主实验 | 规划 |

<a id="sources"></a>

## 来源与版本说明

[PROJECT_BRIEF.md 第 5、13、14 节](sources/PROJECT_BRIEF.md) 指定 M0、M1 和任务清单。M2 起的拆分为本次建议，须在开发前确定具体预算和协议。见 [BENCHMARK.md](BENCHMARK.md)。
