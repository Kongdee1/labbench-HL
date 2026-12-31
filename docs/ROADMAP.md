# LabBench-HL 任务进度与路线图 · 6 个分项完成冻结验证，5 个通过仿真验收

截至 2026-12-31，**T01、T02、T03 有 5 个分项完成了一轮启发式学习，另有 1 个跨任务项目 DH1 完成了单盒往返验证。** 其中偏心抓取、方销对接、固定杯称量、已装料分配和单盒往返通过各自的仿真验收。双件视觉分拣仅设逐回合判据。按 [T01–T08 原任务范围](sources/PROJECT_BRIEF.md)核对，**尚无整项通过最终评估的记录（0/8）**。实机尚未验收。

[分项成绩](#scores) · [八项任务](#tasks) · [配套项目](#support) · [本地与云端](#repos) · [机械分支](#contact) · [近期安排](#first) · [系统阶段](#system) · [研究里程碑](#milestones) · [来源](#sources)

<a id="scores"></a>

## 哪些分项已经完成一轮学习，哪些达到仿真门槛？

按[原研究流程](PROJECT_SPEC.md#loop)，把有开发反馈、规则改写或参数选择、冻结记录和另批样本验证的分项计入学习进度。按任务目标去重，版本迭代、对照组和复跑不另计。是否达标只看各版事先登记的判据。DH1 对应 T01 和 T06，只算一个组合场景。严格的[同预算对照](transfer/README.md#study)尚未完成。

| 分项与版本 | 按预案判断 | 冻结后仿真结果 | 失败或限制 |
|---|---|---|---|
| T01 双件视觉分拣 R5 补充 v1 | **已验证，未设整组通过线**。[T01-dev-1](BENCHMARK.md#evaluation)逐回合判分 | [同一批 18 个新开局](../experiments/t01_validation/r5/README.md#results)，原图和另四组各 18/18，遮挡 40% 时 17/18 | [漏发方块抓取指令并超时](../experiments/t01_validation/r5/README.md#failure)一次。六组不能当作 108 个独立开局 |
| T01-G 偏心抓取 v2 | **通过**。[各组至少 95%，合计至少 98%](https://github.com/Kongdee1/labbench-HL/blob/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact/v2/PROTOCOL.md#grip)，无违规，重点组不回退，连续丢帧无掉落 | [主验证 320/320](https://github.com/Kongdee1/labbench-HL/blob/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact/v2/grip/README.md)，偏心丢首帧从 122/128 提高到 128/128 | 连丢两帧时 32 次均停止，完成 0/32。此项只验抓起与保持 |
| T02-D 方销对接 v2 | **通过**。[各组至少 61/64，合计至少 314/320](https://github.com/Kongdee1/labbench-HL/blob/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact/v2/PROTOCOL.md#design)，无违规，联合组不回退 | [主验证 318/320](https://github.com/Kongdee1/labbench-HL/blob/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact/v2/dock/README.md)，联合组从 22/64 提高到 63/64 | 两次贴壁，未持续满足几何条件。五组复用 64 个位置 |
| T03 固定杯纯水称量 v3 | **通过**。[目标 1,000 ± 10 mg](../experiments/t03_water/v3/PROTOCOL.md#accept)，四组各须 12/12，另验回吸和故障拦截 | [双路复核 48/48](../experiments/t03_water/v3/README.md#result)，主秤单独偏高两组共 24 次均无误回吸、误放行 | 两路同时偏高 120 mg 时误放行 12/12 |
| T03 已装料分配精度 P 系列 | **通过**。[P3](../experiments/t03_precision/p3/PROTOCOL.md#gate) 要求 ±0.2% 容差下五组各至少 4,967/5,000，另验两档迟发偏差 | [P3 正常 24,994/25,000](../experiments/t03_precision/p3/README.md#gate)，+5、+10 mg 两组各 5,000 次均无误放行或误回吸。[P4.1 正常 24,998/25,000](../experiments/t03_precision/p4/README.md#results) | P4.1 两台参考仪表同偏 +0.3% 且工作仪表偏高 5 mg 时误放行 63/200 |
| DH1 单盒往返 h2 | **通过工程初筛**。[标称须 30/30，视觉、机械各至少 29/30，拒绝和旁件全对](../experiments/dry_handoff/v1/PROTOCOL.md#validation)，无淘汰项 | [第二轮](../experiments/dry_handoff/v1/vision/summary.csv)三组往返各 30/30，占位拒绝 30/30，错件拒绝与旁件干扰各 12/12 | [首轮 h1](../experiments/dry_handoff/v1/summary.csv)视觉 26/30，未过线。第二轮两版常规往返均为 90/90 |

**单盒往返的改进在哪里？** [第二轮配对记录](../experiments/dry_handoff/v1/vision/paired.csv)显示，额外低对比度压力组 h1 为 17/30，h2 为 30/30，少了 13 次误拒。这个组不计入主验收。首轮与第二轮开局不同。[原始固定规则与调参对照](../experiments/dry_handoff/v1/CONTROLS.md)因协议错误淘汰，不能据此宣称自主改写优于同预算调参。

**分配精度各版如何比较？** [P1](../experiments/t03_precision/README.md) 间歇颗粒组下界 98.9974%，未超过 99%。[P2.1](../experiments/t03_precision/p2/README.md#results) 提高到 99.8320%。[P4](../experiments/t03_precision/p4/PROTOCOL.md#gate) 的相关纹理组与同期 P3 比较，[视觉冲突拒绝](../experiments/t03_precision/p4/README.md#results)从 1,758/5,000 降至 0/5,000。[P4.1 追加验证](../experiments/t03_precision/p4/VERIFY.md#validation)只跑新策略，误拒 1/5,000，两组组合故障各 5,000 次均无误放行或误回吸。该轮没有同期 P3 对照，不能单独确认相对改进。以上结果不覆盖整站取样和搬运。

<a id="tasks"></a>

## T01–T08 各自还缺什么？

| 任务 | 已有证据与范围 | 下一项可验收的工作 |
|---|---|---|
| T01 抓取与分拣 | [分拣、抓取分别验证](#scores)。[早期试提](../experiments/grip_check/PROTOCOL.md#limits)属调试 | 复查遮挡漏抓。[第三轮低对比与同色干扰](../experiments/t01_validation/README.md#results)各 0/12，仅作回归，两轮开局不同 |
| T02 精密对接 | [机械分支](#contact)方销通过公开仿真验收 | 先复查贴壁和步长敏感性，再按[三组对照](HL_COMPARISON.md#study)比较策略 |
| T03 自适应取液与分配 | [两项分开验收](#scores)。[V5.2](../experiments/t03_water/v5/README.md#results) 的 500 对甘油开发仿真均用到低于标称范围的补加 | [整站判分](t03/README.md#s09)须独立核对来源、杯号、净量和误放行 |
| T04 混合与搅拌 | [方案](OPERATIONS.md#mix)，未见冻结验证 | 先查空件滑移、掉落，另验混匀度和损失 |
| T05 铰接操作 | [空管翻盖开发仿真](#contact)，未见冻结验证 | 复核退出、回弹、锁止及载荷停止 |
| T06 实验室重配置 | [DH1](#scores)已验三座换位下的往返，尚未验证完整重配置策略 | 先验单桌换位重定位与占位拒绝 |
| T07 浓度构建 | [方案](OPERATIONS.md#transfer)，未见冻结验证 | 分开核对对象、配比、均匀度和独立读数 |
| T08 自主实验 | [方案](OPERATIONS.md#instruments)，未见整单验收 | 先核对结果归属和断点恢复，再验预算与停止条件 |

<a id="support"></a>

## 哪些配套项目还在推进？

这些工作支撑八项任务。表中 DH1 与上面的往返验证为同一项目。

| 项目 | 已有材料与验收缺口 |
|---|---|
| 单盒交接 DH1（T01、T06） | [首轮选优](../experiments/dry_handoff/v1/SELECTION.md)、[第二轮视觉复验](../experiments/dry_handoff/v1/vision/PROTOCOL.md)与[成绩](#scores)。样机标定与实机迁移待评审 |
| 多层运输 | [v1 运动学](../experiments/multilevel/v1/README.md#checks)、[v2 接触检查](../experiments/multilevel/v2/README.md#results)。[v3 配对检查](../experiments/multilevel/v3/README.md#results)在 1 ms 步长下原位整程由 0/15 提高到 15/15，下移后侧推虽落座但有碰撞，按原规则 0/3。未做策略搜索 |
| STD-01 部件统一 | [19 项复核队列](../library/standards/review.csv)，先核对首台装配的开度、速度和反馈 |
| 设备接入与仓储 | [模拟收件站](integration/README.md)与[库存事件](architecture/STORAGE.md#ledger)还在设计，待验重复回执和断联恢复 |
| 工作台与评估 | [M1 物理检查](../experiments/2026-12-31-m1-physics.md)、[T01-dev-1 判分与隔离](../benchmark/README.md)可复用，正式评估前须独立评审 |

<a id="repos"></a>

## 本地和 GitHub 分别有哪些记录？

下表是 2026-12-31 核查时的版本快照。只统计 [LabBench-HL](https://github.com/Kongdee1/labbench-HL) 的两个远端分支和三个本地工作区，按提交与任务去重。

| 位置 | 核查版本 | 可查范围 |
|---|---|---|
| GitHub main | [b0ef4d0](https://github.com/Kongdee1/labbench-HL/tree/b0ef4d0be50d340d64e5c82ed3f17b8d53318b23) | 含 T01 第五轮开发、第三轮独立验证、T03 分配精度与 V5.2、多层 v1 |
| 本地 main | `58d0527`，核查时领先 17 个提交 | 新增多层 v2–v3、单盒交接、系统规划、[R5 冻结和独立验证](../experiments/t01_validation/r5/README.md#sources) |
| 本地临时工作区 | `f641352` | 选题比较稿可用 `git show f641352:docs/HL_COMPARISON.md` 查看。未新增实验成绩 |
| GitHub 与本地 labbench/grip-dock-v1 | [5876f38](https://github.com/Kongdee1/labbench-HL/tree/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact) | 接触专项 v1–v7，尚未合并到 main |

DH1 两轮的[首轮汇总](../experiments/dry_handoff/v1/summary.csv)与[第二轮汇总](../experiments/dry_handoff/v1/vision/summary.csv)随后已归档到 [18bdef6 的报告](../experiments/dry_handoff/v1/README.md)。

再次核对版本时，先用 `git ls-remote --heads origin` 查看 GitHub 的提交，再用 `git worktree list` 和 `git status -sb` 区分已提交与正在编辑的材料。只在本地跟踪引用与远端一致时，用 `git rev-list --left-right --count origin/main...main` 统计两端各自独有的提交。

<a id="contact"></a>

## 独立机械分支有哪些能复用的证据？

[机械分支](https://github.com/Kongdee1/labbench-HL/tree/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact) 的记录按提交固定。未将其实现合入主线。不同工装、不同判据分别报告。

| 版本 | 观察和边界 |
|---|---|
| [v1 抓取与对接](https://github.com/Kongdee1/labbench-HL/blob/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact/README.md) | 两项均通过旧版验收，分别为 190/192、192/192。新版改变工装或保持条件 |
| [v2 抓取与对接](#scores) | 两项分别通过新版门槛，与主线[试提诊断](../experiments/grip_check/README.md)分开 |
| [v3](https://github.com/Kongdee1/labbench-HL/blob/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact/v3/README.md) 空件取放 | 六类空件各 13 个场景完成。使用另一套龙门和夹爪。384 孔板引用图纸两页总长分别为 124.76 和 127.76 mm，具体型号与实测待核 |
| [v4](https://github.com/Kongdee1/labbench-HL/blob/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact/v4/README.md)–[v5](https://github.com/Kongdee1/labbench-HL/blob/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact/v5/README.md) 几何设计 | 从侧轴摇臂改为固定单片撬头，均为候选。旧设计以 `2bfa7fa` 的图和检查记录留档 |
| [v6](https://github.com/Kongdee1/labbench-HL/blob/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact/v6/README.md) 局部开盖 | 视觉补偿组到位 336/420，84 次载荷停止。撤支撑 1 s 后仍至少 90° 的有 224 次 |
| [v7](https://github.com/Kongdee1/labbench-HL/blob/5876f387e03605c8c0834ee77cb9292ff9c4c46c/experiments/contact/v7/README.md) 带弹片管架 | 在 27 N 等效关盖载荷假设下，完整循环由无弹片的 224/420 提至 336/420，仍有 84 次开盖预停。真实定位、寿命和密封待测 |

有分支对象的本地副本可只读查看下列原件，无需切换工作区。只含主线的副本可能缺少相应对象。

```sh
git show 5876f38:experiments/contact/README.md
git show 5876f38:experiments/contact/v2/README.md
git show 5876f38:experiments/contact/v3/README.md
git show 2bfa7fa:experiments/contact/v4/DESIGN.md
git show 2bfa7fa:experiments/contact/v4/history/rev1.json
git show 5876f38:experiments/contact/v5/README.md
git show 04788b4:experiments/contact/v6/README.md
git show 5876f38:experiments/contact/v7/README.md
```

<a id="first"></a>

## 第一轮可以同时做哪些工作？

建议先用 [T02 方销对接](HL_COMPARISON.md#choice)检验同预算下自主改写能否优于固定规则或调参。T01 分拣作视觉参照，T03 检验计量误放行。单盒交接用于设备接入仿真，实物迁移另行评审。

| 顺序 | 交付人和产物 | 看到什么才继续 |
|---|---|---|
| 现在可做 | 策略维护者复查 T01 遮挡漏抓并提出再次观测方案。机械与控制维护者填[首台装配表](../library/assemblies/dry-v0.csv)。计量与评估维护者提交 [T03 整站事件与判分草案](t03/README.md#s09) | 旧验证样本只作回归，保留漏抓与误选反例。明确实际可用信号和时限。整站能从轨迹独立重算交付 |
| 接口评审后 | 仿真维护者整理[单盒交接](transfer/README.md)回归场景。设备维护者用[模拟收件站](integration/README.md)核对状态与交接权 | 放置、取回、错误位置和占位拒绝分开判分。重发回执、断联、错件不会造成重复交付 |
| 新场景验收后 | 基线、调参和程序改写团队先检查对照兼容性，再另立[同预算对照](transfer/README.md#study)，分别冻结。独立评估者出具分组报告 | 未见场景有配对结果，所有违规和干预有记录。没有优势也保留结论，不能改判据选胜者 |
| 装配与验证通过后 | 硬件和安全负责人提交标定、风险与授权记录。获得明确授权后才做同部件干式对照 | 在同一装配版本和同一策略哈希下报告两端差异。若要调参或换件，另立版本、另报结果 |

[STD-01](../library/standards/README.md)贯穿各阶段。先核对影响首台样机的 S01、S13，整板和高瓶问题在扩展前解决。逐项任务、分工和勾选状态以 [TODO.md](../TODO.md) 为准。

<a id="system"></a>

## 从基本操作到实验室，每次扩大什么范围？

| 阶段 | 交付范围与负责人 | 验收重点和停止条件 |
|---|---|---|
| ① 单桌基础动作 | 机械与策略团队交付识别、抓放、退出、取回。空盒从 A 到 B，C 为干扰座 | 有独立落座与身份记录。错件、掉落、占位仍放行时先修复。实机证据独立列出 |
| ② 一个设备入口 | T02、T05、T06 负责人分开增加定位、入口、门锁和托盘。设备负责人提供模拟回执，仓储负责人管理单层库存 | 同一物件可交接和收回。锁止前不得处理，未释放不得取件。失联时能重建最后位置与控制方 |
| ③ 一个计量工作站 | T03 负责人先在固定接收端复核模拟水交付，再与送杯、取杯和归位联调。T04 单列空件运动及虚拟混匀 | 独立核对身份、净量、损失和最终去向。错杯、共偏和接触假重单列。动作完成不能代替质量合格 |
| ④ 多设备工单 | T07 负责人在模型可独立判定后验证虚拟配液。T08 负责人将反应、检测作为模拟设备任务，接收状态及结果 | 交付记录、混匀证据与独立读数能逐件对应。处理完毕但无结果时保持待核。具体工艺另行立项 |
| ⑤ 单层运行与扩建 | 调度、仓储和场地负责人交付[平面与容量比较](architecture/STORAGE.md#capacity)，再评估跨层运输 | 同批工单比较单层、缓存、并行和多层。先消除干涉、错交与重复动作，再看等待、吞吐、占地和干预 |
| ⑥ 受控范围内无人值守 | 运行负责人按班次纳入接单、库存、调度、检测、放行、归档、补给、回收、维护和恢复。研究团队另评下一轮任务规划 | 公布覆盖范围、最长无干预时段、人工分钟/班、异常恢复率与未解决步骤。超出授权或状态不明转人工，逐项关闭缺口后才扩大运行范围 |

调度仿真、布局草图和设备模拟可提前开展。阶段表约束的是联合验收。每项能力分别标清场景版本、开发或冻结验证、是否实物、人工前置条件。整条工单只能按已连通且独立核过的部分报告。

<a id="milestones"></a>

## 原研究里程碑怎样与系统规划对应？

| 里程碑 | 负责人与交付 | 当前边界 |
|---|---|---|
| M0 需求与结构 | 维护者交付原始需求、接口、参考核查和目录 | [项目规范](PROJECT_SPEC.md)和[文档索引](README.md)已有入口 |
| M1 工作台 | 仿真维护者交付桌面、相机、接触和复现检查 | 有[物理诊断记录](../experiments/2026-12-31-m1-physics.md)。仅代表模拟工作台 |
| M2 独立判分 | 评估维护者交付版本化评分、回放和隔离 | [T01-dev-1](BENCHMARK.md)已用于开发。正式使用前独立审查入槽、姿态、持续静止、释放、超时、越界和隔离 |
| M3 策略比较 | 基线维护者和发现代理分别交付匹配预算、冻结版本、回归及失败记录 | [DH1 对照](../experiments/dry_handoff/v1/CONTROLS.md)有兼容性问题，严格同预算比较待做。参考源码不得进入发现环境 |
| M4 以后 | 硬件与研究团队按系统阶段扩展任务和设备 | 同部件迁移、工作站联调和实验室运行分别立项。按[实物要求](HARDWARE_SPEC.md#hardware)审查和授权 |

<a id="sources"></a>

## 来源与更新规则

- [PROJECT_BRIEF.md 第 1、5、13–14 节](sources/PROJECT_BRIEF.md)、[PROJECT_SPEC.md](PROJECT_SPEC.md)、[AGENTS.md](../AGENTS.md) 与 [BENCHMARK.md](BENCHMARK.md) 定义任务、权限和证据边界。M2 起的阶段拆分为规划建议。
- 主线见[实验索引](../experiments/README.md)、[操作清单](OPERATIONS.md)和 [T03 六周预案](t03/README.md#s10)。六周仅为该课题的原定研究安排。独立分支原件见[上面的 Git 路径](#contact)。
- 每次评审后由课题负责人更新本页的证据、下一步和提交，报告原件按版本保留。同步更新[任务清单](../TODO.md)与[总览](plan/index.html)。
