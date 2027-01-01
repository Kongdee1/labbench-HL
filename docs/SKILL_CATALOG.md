# 分层技能库 · 调研、分层依据与逐项清单

本页回答三件事：成熟产品怎么分层、我们为什么这样分、每一层有哪些技能以及各自做到哪一步。现阶段只做小脑，工单由确定性程序下发，不接大模型。技能契约与四种结果见[技能层实现](SKILLS.md)，总体规划见[大小脑规划](PLAN_HL.md)。

[调研](#survey) · [分层依据](#why) · [L1 原语](#l1) · [L2 技能](#l2) · [L3 工序](#l3) · [复用与缺口](#reuse) · [来源](#sources)

<a id="survey"></a>

## 成熟产品是怎么分的

| 产品 | 分层方式 | 我们拿来用的 | 没有照搬的 |
|---|---|---|---|
| [Opentrons Python API](https://docs.opentrons.com/python-api/building-block-commands/) | 两层：building block 命令（取放枪头、吸、排、吹、混、气隙）与 complex 命令（transfer、distribute、consolidate）。后者把取放枪头和多孔循环包进去，并用 [liquid class](https://docs.opentrons.com/python-api/complex-commands/) 决定气隙、吹出等行为 | 两层划分：原语只做一件事，技能负责把一串原语和耗材处置包成可核验的一步。液体类别这个想法变成技能参数里的「介质档位」 | 它的 complex 命令只负责把动作排好，不产出独立证据。我们的技能必须留证据，否则是 `uncertain` |
| [PyLabRobot](https://pmc.ncbi.nlm.nih.gov/articles/PMC10369895) | 四个通用原语（吸、排、装头、退头）由各后端实现，transfer 等在上层组合；Resource 树描述台面；tracker 在下发前先校验 | 通用原语只有少数几个、上层组合、下发前先校验这三条 | 它的校验针对账面状态。我们另要求现场读数回答前置条件 |
| [SiLA 2](https://docs.unitelabs.io/connector-development/concepts/sila/) | 设备能力组织成 Feature，内含 Command 和 Property，参数有类型和约束 | 技能目录就是按这个形状写的：参数有类型、单位、上下限 | 协议本身（gRPC）暂不实现 |
| [Hamilton TADM](https://www.labmanager.com/real-time-monitoring-of-pipetting-processes-19004) | 每个通道记录吸排过程的压力曲线，与按液体类别设定的包络比较 | 移液技能用压力判断堵针、吸空和黏稠 | 我们不用预存包络，而是现场测响应再决定流速，因为器件参数还没定 |
| [Opentrons Flex 错误恢复](https://docs.opentrons.com/flex/touchscreen/protocol-run/)、[Formulatrix FLO](https://help.formulatrix.com/flo/2.7/Content/Troubleshooting/Error_Recovery/Error_Recovery.htm) | 把故障分类并给出可选恢复动作：重试、换头、跳过、放弃；FLO 还区分吸取期与排出期的碰撞处理 | 故障要分类、恢复要按类型给选项，而不是一律重来 | 他们的恢复靠人在屏幕上点。我们现阶段没有人，所以技能只停、只报，交由编排器决定 |
| [Intrinsic Flowstate](https://www.intrinsic.ai/blog/posts/introducing-intrinsic-flowstate) | 技能是可复用模块（位姿估计、操作、带力的插入、路径规划），放在目录里供流程图调用 | 技能目录＋上层流程的形状 | 它的流程编辑面向人。我们的计划由程序生成 |
| [Automata LINQ](https://www.automata.tech/blog/making-error-handling-better)、[Biosero GBG](https://biosero.com/how-does-a-lab-scheduler-work/) | 调度层负责资源占用、时序和重排，与设备驱动分开 | 调度与技能分开。排程留在编排器 | 本阶段只有一张单，不做并发排程 |

一句话：这些产品都把「一件设备能做什么」和「一步工序要什么证据」分在两层，我们也这样分，但多加一条——每个技能必须能说出「这一路读数不可信」，这是它们大多交给人来判断的那部分。

<a id="why"></a>

## 为什么是四层

| 层 | 是什么 | 换设备时改哪里 | 谁来写 |
|---|---|---|---|
| L0 能力编号 | 97 项已冻结的执行与判分程序，以及设备适配 | 只改适配层的单位、坐标和回执解析 | 已冻结，不改 |
| L1 原语 | 一次物理动作：走一步、读一次、发一条指令。不做判断 | 按装置重写 | 装置适配方 |
| L2 技能 | 一件可核验的事：落座、穿刺、找液面、计量交付、混匀、检漏、读曲线。带参数、前置条件、证据和四种结果 | 不改。阈值现场测，不写死 | 本线 |
| L3 工序 | 一张工单里的一段：配一个孔、跑一个程序、出一个孔的结果 | 不改 | 编排器 |

分界的判据只有一条：**能不能单独判对错。** 能，就是技能；不能，就是原语。所以「下探 0.1 mm」是原语，「穿过隔膜并停在落针窗口内」是技能。

<a id="l1"></a>

## L1 原语

每个装置对外只开放登记过的几个方法，技能拿不到别的。原语本身不判断对错。

| 装置 | 原语 | 说明 |
|---|---|---|
| 定位座 | `sense`、`place`、`dither`、`spec` | 落差读数与重复定位精度；重力不保证到位，所以要抖一下再确认 |
| 穿刺轴 | `sense`、`move`、`spec`、`hold`、`withdraw` | `move` 返回步内力峰值。只在步末读一次会漏掉穿透瞬间，这是本轮改的接口。退针前必须 `hold` 压住管子，否则管子会跟着针一起被提起来 |
| 液面探头 | `sense`、`move` | 归一化信号与针尖离底高度 |
| 计量泵 | `sense`、`drive`、`weigh`、`order`、`enter`、`leave` | 压力与活塞位置、独立称量、目标体积与分辨率 |
| 混匀 | `sense`、`spin` | 不均匀度、起泡、指令转数与实际转数 |
| 热台 | `sense`、`heat`、`targets`、`cut` | 台面与参考井两只传感器；`cut` 断独立继电器 |
| 清洗 | `sense`、`wash` | 残留读数 |
| 检漏 | `sense`、`charge`、`wait` | 压力与温度 |
| 光学 | `read` | 四十个循环的荧光值 |

<a id="l2"></a>

## L2 技能清单

**本线新做的九个**（[实验报告](../experiments/cerebellum/v1/README.md)，冻结验证 35,539/35,600，误放行 0，89 种特殊情况）：

| 技能 | 做什么 | 拒绝的理由举例 | 状态 |
|---|---|---|---|
| `seat_carrier` 落座 | 把载体放进定位座，抖一下再确认到位 | 底面垫了脏东西、抖不动、探头失效、余量不够 | 冻结验证 |
| `pierce` 穿刺进针 | 穿过隔膜，压住管子再退针 | 没有膜、膜已老化、下面还有一层、顶到硬物、力传感器失效、压不住管子 | 冻结验证 |
| `find_level` 找液面 | 确定液面高度 | 空、低于死体积、只有泡沫或液膜、探头失效 | 冻结验证 |
| `meter` 计量交付 | 吸取并排出指定体积，另一路复核 | 堵针、吸空、管路漏、换算系数偏、挂滴、称量失效、定位环架住称重路径 | 冻结验证 |
| `mix_to_uniform` 混到均匀 | 混匀并确认均匀度 | 失步、混不动、起泡、光学失效 | 冻结验证 |
| `thermal_profile` 温控段 | 按时温曲线保持 | 传感器不一致或卡死、加热器不听指令、到不了温 | 冻结验证 |
| `rinse_needle` 洗针 | 洗到残留低于库里的上限 | 洗不干净、洗液本身脏、泵不出液、探头失效 | 冻结验证 |
| `seal_check` 检漏 | 加压判断封膜是否漏 | 漏、慢漏、阀未闭、压力表卡住 | 冻结验证 |
| `read_curve` 读曲线 | 从荧光曲线求 Cq，或在扩增量有上限时判阴性 | 信号太弱、光路失效、循环缺测、升得太晚、噪声高过可报的最小扩增量 | 冻结验证 |

**已有可复用的**：

| 技能 | 出处 | 现状 |
|---|---|---|
| `fetch_carrier`、`seat_and_lock`、`meter_transfer`、`pierce_and_reseal`、`mix_well`、`hand_off_device`、`attribute_reading` | [技能层](SKILLS.md)（PR 4） | 契约与编排已就绪，执行仍是仿真桩。本线的八个技能正是给它们填执行的 |
| 偏心抓取、方销对接 | [接触任务 v2](../experiments/contact/v2/README.md) | 冻结验证 320/320 与 318/320，MuJoCo 仿真。下一步按新的运动学座重测 |
| 空件取放、翻盖与回扣 | [contact v3、v6、v7](../experiments/README.md#contact) | 机械核验与开发阶段。穿刺密封定案后，开盖降级为边界能力 |
| 整室搬运与设备交接 | [MO1–MO4、H1–H3](../experiments/README.md) | 冻结验证。按工单调度与回执核对可直接复用 |
| 称量复核、按质量给料 | [P1、P4](../experiments/t03_precision/p4/README.md) | 共同偏差压力组仍有误放行，未解决 |
| 核对杯号、称固体、查电极、溶解到澄清、测空白、加液到终点、复核电极 | 化学线 `skills/titration.py`（PR 3） | 已接统一契约，25 种特殊情况已验证，极弱酸样品仍有误放行 |

<a id="l3"></a>

## L3 工序

QP1 闭管 qPCR 的一张单按现有技能拆成：取板与就位 → 逐孔（穿刺、计量预混液、计量模板、混匀、检漏）→ 交热循环与光学设备 → 读曲线并绑定孔号 → 结单。对照属于工单本身，缺无模板阴性对照或标准曲线就在第一个动作前拒绝。化学线 CH1 的工序在 `skills/titration_order.py`。

<a id="reuse"></a>

## 复用结论与缺口

- **直接复用**：技能契约、编排器、97 项能力编号、整室搬运与设备交接、抓取与对接策略、滴定的七个技能。
- **改造后复用**：EP 管开盖系列降级为边界能力；标准件按[机器实验室器件库](../library/MACHINE-LAB.md)的改造项标注。
- **重做**：移液、混匀、温控、检漏、读数这几件的执行逻辑本轮重写，因为旧实现要么只有接口示例，要么依赖人工判断。
- **器件库缺口已补齐**：针的轴向承载上限、封膜的压降判据（只判粗漏）、气室顺应性、荧光单循环噪声、落座抖动与重复定位精度、退针阻力与管座保持力，都已在库里登记，技能按库里的值重训并重新冻结过。
- **两个器件指标已因此定下来**：光学单循环噪声上限 0.002 RFU（`optics.cycle_noise_rfu_max`），否则每张单的无模板对照都判不了阴性；针的轴向上限由 8 提到 12 N，隔膜加了穿刺力 ≤6 N 的采购要求。两项改完，整单完成率从 22% 升到 85%。边界条件：实测穿刺力若超过 9 N，不能再提针的上限。
- **选型问题已解决**：syringe20 的 1 µL 分辨率做不了 QP1 的 2 µL 模板步（容差 ±0.15 µL），器件库已另登记 micro-dose 细泵（0.02 µL），`meter` 现在按它训练，syringe20 只做粗加。
- **整单已跑通**：九个技能接到 QP1 工单上跑 560 张单，没有一张故障单报完成，460 张故障单全部停在预期的那一侧，常规单 85/100 整张做完，见[整单验证](../experiments/cerebellum/v1/README.md#串成一张整单之后)。
- **还没做**：未接 MuJoCo 接触模型；特殊情况各只测一种幅度；并发排程没做；节拍未含龙门行程（库里登记的选型下限是 Z 轴 60 mm/s，不是冻结 T01 用的 150 mm/s）。
- **门联锁与污染件回流不在这 88 组里**：主线程用穷举状态机验过两道门加滑槽共 12 个可达状态，直接引 `experiments/parts/v1/boundary.py` 的结果。

<a id="sources"></a>

## 来源

调研链接在[调研](#survey)表内。仓库内依据：[技能层](SKILLS.md) · [能力表](capabilities/README.md) · [实验索引](../experiments/README.md) · [器件库](../library/README.md) · [参考项目核查](REFERENCES.md)
