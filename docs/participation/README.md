# LabBench-HL 如何参与翁家翌的启发式学习社区

2027-01-01（北京时间）核对。[翁家翌 Jiayi Weng](https://trinkle23897.github.io/cv/) 的 GitHub 账号是 [Trinkle23897](https://github.com/Trinkle23897)。**优先把实验室空件交接整理为可复现的跨领域案例。** [空件编排 MO1](../../experiments/mobile_order/v1/REPRODUCE.md)已有冻结版本、对照、失败与复现命令。桌面五项缺原题成绩，真机移动挑战缺实测，两者均不能宣称达标。尚未报名、发帖或提交贡献。

[参与入口](#routes) · [逐项差距](#audit) · [投稿准备](#next) · [英文草稿](#draft) · [依据](#sources)

<a id="routes"></a>

## 哪些入口适合当前的仿真工作？

| 入口 | 参与方式与时间 | 当前判断 |
|---|---|---|
| 翁家翌的 [Learning Beyond Gradients](https://github.com/Trinkle23897/learning-beyond-gradients#community-efforts) | 作者曾于 2026-05-25 合并 [PR #20](https://github.com/Trinkle23897/learning-beyond-gradients/pull/20)，将独立视觉实验加入 README 的 Community Efforts。未查到统一征稿或截止日 | **最符合本项目方向。** 可先询问是否愿意收录实验室机器人案例，若接受，再提仅改 README 的简短链接。合并先例不保证收录 |
| [Beating Neural Nets with Code](https://github.com/Trinkle23897/beating-neural-nets) | 本人研究文章和复现材料。[公开议题](https://github.com/Trinkle23897/beating-neural-nets/issues)中未找到实验室任务报名表 | 可用来核对研究方法。转笔等演示有各自的对照条件，未见通用实验室榜单 |
| [桌面五项倡议][desk] | 在 X 引用作者文章或提及 `@Trinkle23897`，未查到截止日。作者已有[首批复测][review] | 要做原题才能提交相应成绩。尚未确认后续征集状态 |
| [真机移动挑战][real] | 面向个人、实验室和公司，帖中明确不限时。X 发真机视频和 GitHub 链接，提及 `@Trinkle23897`，README 写环境与复现方法 | 可先问轮式移动台的自主行驶和精确靠站是否属于 locomotion。没有证据表明静止臂取放、工单编排或移液单独适用 |
| 独立社区 [Awesome HL Experiments](https://github.com/qianjinhao/awesome-hl-experiments#contribute) | 按贡献说明开 Issue，附原帖、提交版本、对照、指标、试次数、留出设置与一个失败。接受负结果 | 可在发布案例后推荐。维护者独立于翁家翌。另一个 [Awesome Solved JEPA](https://github.com/Tesla-SHT/awesome-solved-jepa/blob/main/CONTRIBUTING.md) 要求与原声明直接相关，暂不推荐投通用实验室动作 |

<a id="audit"></a>

## 哪些要求已有证据，哪些仍未完成？

启发式学习（HL）看的是编程代理怎样从运行结果中发现问题、改写决策程序并再试。运行时使用冻结程序。[作者文章](https://trinkle23897.github.io/beating-neural-nets/)与[本地研究对照](../HL_COMPARISON.md#study)分别说明方法和本项目建议。

| 检查项 | 外部口径 | LabBench-HL 的证据与限制 |
|---|---|---|
| 程序如何学到新规则 | 真机挑战要求用公众可用的大模型，展示有意义的反馈、修改和前后差异。开发可全程在仿真中 | [DH1 开发记录](../../experiments/dry_handoff/v1/README.md#learning)保留了释放后再接触、分段松爪及低对比度误拒后的视觉修订。仍应补齐模型公开版本、提示、预算和各次修改的复现范围 |
| 桌面原题 | [四项演示和扰动演示](https://roboparty.github.io/INTACT-Zero/)包括排字母、魔方转面、白板笔插入、耳机入盒和排字母中途遭推移。无示范，一份约 5 KB 代码覆盖五项 | [T01](../../experiments/t01_validation/r5/README.md#sources)单项源文件为 6,529 字节，未覆盖这五题。复测中有 6,287 字节被认可，未见 5,120 字节硬限、纯 RGB 或自动猜任务的统一要求 |
| 桌面逐项复测 | [作者复测][review]分别检查常规和另换物体初位，每项两组成功率均达到 99%。[补充回复][deskcopy]要求防止记住固定开局，建议分开开发和测试 | [T01 验证](../../experiments/t01_validation/r5/README.md#results)常规 18/18，40% 遮挡 17/18。遮挡、换初位、中途推移是三种条件。单项小样本和跨题平均均不能代替逐项结果 |
| 移动控制范围 | [真机帖 1–4][real]允许经典控制、底层电机控制与状态估计。禁止神经网络承担移动控制，环境或厂商 SDK 内的移动决策也须披露 | [移动工作台](../architecture/mobile/README.md#vision)处于规划阶段。需公开底盘到驱动的控制调用链及读数权限，不能用导航指令掩盖控制器。仅列 PID 或路径搜索算法不能证明代理改写 |
| 实机复现和成功率 | [真机帖 5–7][real]要求无遥控实机视频、开源策略、仿真配置、评测程序，允许接口和传感器标定适配。预先定义成功，冻结后原则上随机初态连续至少 10 次独立实测，成功率至少 90%。特殊任务可提前另定合理标准 | [P0–P2](../status/README.md#orders)的 85 次归还、97 次按要求停止和 1 次未完成均来自仿真。仍缺实机视频、版本一致性证明和包括失败的连续日志。不得用正确拒绝填充归还数 |
| 迁移与署名 | [真机帖 8–10][real]记录首次直接迁移的成功率、实机反馈后的改写次数、耗时和改善，注明借鉴与原创贡献 | 暂无实测，以上数据应留空。先做[硬件与安全评审](../transfer/README.md#gates)，另获授权后才可执行 |

<a id="next"></a>

## 如何准备第一份可核查的贡献？

1. **策略与评估负责人先固定一个问题。** 建议以同一空件的送达、复认和取回为题，说明哪些输入是传感器，哪些是模拟回执。若加入移液，另按[体积任务](../t03/VOLUME.md)报告 µL，天平只做校准，原质量成绩不折算为体积达标。
2. **独立复核员在发布前复跑。** 先锁定任务、环境、判据、策略哈希和预算，再用未见开局分别报正常、干扰、故障停止、错放行和超时。保留完整分母、失败回放与对照。固定规则、调参和改写程序同预算配对是本项目建议，原 [DH1 对照](../../experiments/dry_handoff/v1/CONTROLS.md)有协议错误，不能用于证明 HL 胜过调参。
3. **仓库维护者核对公开材料。** [项目仓库](https://github.com/Kongdee1/labbench-HL)可公开访问。发布时在全新目录按固定提交复现，确认依赖、脚本、数据、媒体、许可与引用齐全。本地分支上的新结果须另核对是否已公开。先提交复核材料，获得对外发布授权后再发帖或向社区推荐。

<a id="draft"></a>

## 可用于社区索引的英文草稿

优先考虑新案例 MO1。下方使用本地相对链接，发布后改为公开固定提交的链接。项目总许可证仍[待所有者选择](../PROJECT_SPEC.md#limits)。尚未确认该分支公开可见或取得活动收录。

> **[LabBench-HL](../../experiments/mobile_order/v1/REPRODUCE.md)** investigates how a coding agent can repair a laboratory robot's work-order logic from simulated failures. A 2,546-byte Python policy completed 640/640 paired dry orders, compared with 289/640 for a retry-only baseline. It checked identity after a lost acknowledgment and switched stations when a port was busy. A longer delay still caused an early stop. The report includes the simulator, policy history, failure example and command traces for evaluation as a custom discrete-event study.

另一份备选只引用已归档的 DH1 第二轮。可作为 Community Efforts 的候选条目。投独立合集时再附发布帖和[第 24 例失败对照](../../experiments/dry_handoff/v1/README.md#results)。

> **[LabBench-HL](https://github.com/Kongdee1/labbench-HL/blob/2f18c2d3601028927c69ca2dc3964c34ee26bdbd/experiments/dry_handoff/v1/README.md)** explores whether a coding agent can improve simulated laboratory handoffs from failure feedback. After false rejections under low contrast, the agent revised the visual decision rule. Both frozen policies completed 90 of 90 paired main trials. On a separate low-contrast test, completed round trips rose from 17/30 to 30/30. The report includes a failed return and its replay. This is a simulation study of a custom task.

<a id="sources"></a>

## 原件与核查边界

- [本人简历](https://trinkle23897.github.io/cv/) · [研究仓库及社区案例](https://github.com/Trinkle23897/learning-beyond-gradients#community-efforts) · [作者对策略公开的反馈](https://github.com/Trinkle23897/learning-beyond-gradients/pull/19) · [后续文章仓库](https://github.com/Trinkle23897/beating-neural-nets)
- [桌面倡议][desk] · [复测原帖][review] · [真机移动原帖][real]。本次不能直接读取 X，按[倡议与回复的可读副本][deskcopy]、[复测副本][reviewcopy]和两处转引的真机全文（[转引一](https://teapaw.org/angel_flowstate)、[转引二](https://www.teapawt.org/lidangzzz)）交叉核对。转引页随时间滚动，投稿前须复核置顶更新和任务适用范围。
- [HL_COMPARISON.md](../HL_COMPARISON.md) · [DH1 README.md](../../experiments/dry_handoff/v1/README.md) · [配对统计 paired.csv](../../experiments/dry_handoff/v1/vision/paired.csv) · [T01 README.md](../../experiments/t01_validation/r5/README.md) · [阶段报告 README.md](../status/README.md) · [项目规则 AGENTS.md](../../AGENTS.md)

[desk]: https://x.com/Trinkle23897/status/2137792253796175998
[review]: https://x.com/Trinkle23897/status/2138156935421755597
[real]: https://x.com/Trinkle23897/status/2138391328027443515
[deskcopy]: https://www.nitter.gq/Trinkle23897/status/2137792253796175998
[reviewcopy]: https://www.nitter.gq/Trinkle23897/status/2138156935421755597
