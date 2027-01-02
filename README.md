# LabBench-HL · 面向全自动化实验室的机器人与启发式学习

我们的目标是让一套机器人系统接收工单，到不同柜子取件，完成转移、称量与设备交接，把结果归到正确的容器和孔位，再清退耗材、归还原件。**人或上层程序确定实验目标、先决条件和验收要求，机器人负责把目标排成可执行的动作。** 当前处于仿真与设计阶段，部件均暂用。

**[PCR01 v5 夹爪强度与反馈延迟](experiments/pcr/v5/index.html)** · [同单结果](experiments/pcr/v5/README.md#pairs) · [连续开合和公差复测](experiments/pcr/v5/README.md#recheck) · [零件与冲突](library/review-pcr-v5.json)

**[PCR01 v4 侧滑锁止和夹爪变形](experiments/pcr/v4/index.html)** · [三版对照](experiments/pcr/v4/README.md#pairs) · [上拉反例与挠度](experiments/pcr/v4/README.md#forces) · [36 项暂用件](library/parts/pcr-v4.csv) · [装配冲突](library/review-pcr-v4.json)

**[PCR01 v3 满架取管、管套装卸和多用途夹爪](experiments/pcr/v3/index.html)** · [固定凸起的受力与局限](experiments/pcr/v3/README.md#rib) · [与 v2 同单对比](experiments/pcr/v3/README.md#pairs) · [八种操作](experiments/pcr/v3/README.md#tools) · [暂用件冲突](library/review-pcr-v3.json)

**[PCR01 v2 单管抓放、定位和翻盖](experiments/pcr/v2/index.html)** · [与 v1 同单对比](experiments/pcr/v2/README.md#pairs) · [偏位和卡盖复测](experiments/pcr/v2/README.md#faults) · [动作明细](experiments/pcr/v2/validation/actions.csv) · [暂用件冲突](library/review-pcr-v2.json)

**[PCR01 v1 四管教学实验三维仿真](experiments/pcr/v1/index.html)** · [从冷冻库存到读胶](experiments/pcr/v1/README.md) · [动作与能力对应表](experiments/pcr/v1/actions.csv) · [试剂和耗材](library/assemblies/pcr-v1.json) · [五泳道判读](experiments/pcr/v1/index.html#read)

**[MO4 三车整室联调](experiments/mobile_order/v4/index.html)** · [腕部读码与整盒交接](experiments/mobile_order/v4/index.html#handoff) · [同单对照与恢复时间](experiments/mobile_order/v4/README.md) · [暂用件冲突](library/review-mobile-v4.json)

**[三车共用通道三维仿真](experiments/mobile_order/v3/index.html)** · [H3 备用位回放](experiments/mobile_order/v3/index.html#queue) · [MO3 运输与接触](experiments/mobile_order/v3/README.md) · [H3 调度报告](experiments/device_handoff/v3/README.md) · [MO3.1 体积对照](experiments/mobile_order/v3_1/README.md)

**[单车移动与抓放仿真](experiments/mobile_order/v2/index.html)** · [腕部图像与接触验证](experiments/mobile_order/v2/README.md) · [H2 多单排队回放](experiments/mobile_order/v2/index.html#queue) · [H1 与 H2 对照报告](experiments/device_handoff/v2/README.md)

**[H1 从取件到八区色标复核](experiments/device_handoff/v1/index.html)** · [整单实验报告](experiments/device_handoff/v1/README.md) · [模拟仪器与回执](docs/integration/mobile/H1.md) · [576 张验证单](experiments/device_handoff/v1/validation/orders.csv)

**[97 项工作能力与工单回放](docs/capabilities/index.html)** · [C3 逐项优化报告](experiments/capabilities/v3/README.md) · [97 项对照表](experiments/capabilities/v3/validation/actions.csv) · [逐次改善与回退](experiments/capabilities/v3/paired.csv) · [四档体积误差](experiments/capabilities/v3/validation/volumes.csv)

[C2 连续工单报告](experiments/capabilities/v2/README.md) · [逐项执行表](experiments/capabilities/v2/coverage.csv) · [97 项观测值](experiments/capabilities/v2/measurements.csv) · [C1 参数](experiments/capabilities/v1/parameters.csv) · [机构冲突](experiments/capabilities/v1/compatibility.csv) · [原表](docs/capabilities/actions.csv) · [启发式学习结果](experiments/mobile_order/v1/README.md) · [体积移液与校准](docs/t03/VOLUME.md) · [社区参与评估](docs/participation/README.md) · [English reproduction](experiments/mobile_order/v1/REPRODUCE.md)

**[交互式整室总图](docs/architecture/mobile/index.html)** · [四种布局与取舍](docs/architecture/mobile/README.md#choose) · [一张完整实验工单](#mission) · [大小脑与技能层](#hl-plan) · [已验证的能力](#evidence) · [近期优先级](#now) · [初始化](#start) · [仓库目录](#docs)

![左侧分柜储物与领用耗材，中央移动台带一台机械臂、腕部相机、随行架和移液头，后方固定大台负责称量，右侧是仪器与回收区](docs/architecture/mobile/room-v1.png)

图 1　[移动工作台与整室分区](docs/architecture/mobile/index.html#room)。图为本项目的概念渲染，未按比例绘制。原来的[单臂工作岛 v2](experiments/multilevel/island_v2/index.html)保留作固定工位对照。[原图与来源](docs/architecture/mobile/README.md#sources)

<a id="mission"></a>

## 整间实验室怎样完成一张工单？

已经跑通的[四管教学 PCR 数字工单](experiments/pcr/v1/README.md#actions)用三台车连接冷冻柜、洁净配液台、热循环仪和电泳成像位。每份待判模板都有分装管、反应管、泳道和结果回执。三车运输整盒，[固定工位](experiments/pcr/v5/README.md#motion)逐支求解空管接触。两者共用工单时钟，体积仍按账核验。

以**合成核酸参考品的盲样浓度复核**为设计例。科学上，要分清读数变动来自样品差异、转移偏差还是仪器漂移。工程上，要能证明哪只管、哪个孔、哪次交付对应哪份原始结果。首轮用空件、模拟液和数字读数验证这些关系，尚未开展该实验。

| 环节 | 由谁完成 | 必须留下的证据 |
|---|---|---|
| 到柜取件 | 移动台到站锁定。车载相机认工位，腕部相机读条码或标签，夹具拿单件底座 | 站口、原格、单件号、标签图像。无法唯一确认就暂停。腕部读码通过验证后可省去专用扫码站的往返 |
| 随行操作 | 单臂换夹具、空气置换头或正位移头。停车后可在小台上操作，移动前封闭载具并收臂 | 工具锁定、枪头盒与孔位、余量、接收器及废弃去向 |
| 大台作业 | 固定台布置管架和盒。移液按指定体积执行，混匀效果另验 | 目标体积、容差、孔位、校准版本和均匀性证据。天平仅用于独立校准，称量另立工单 |
| 送检与归档 | 按工单交到指定读数设备。其他工单可接离心机。外部系统接收原始文件与版本 | 接收、完成、允许取回、物理归还与外部入账分别确认，断网不能触发重复动作 |

[完整实验与科学问题](docs/architecture/mobile/README.md#experiment) · [移动定位与腕上扫码](docs/architecture/mobile/README.md#vision) · [移液和耗材循环](docs/t03/MOBILE.md) · [结果接口与掉线示例](docs/integration/mobile/README.md)

## 启发式学习要解决什么？

编程代理依据开发场景的失败改写可读的控制程序。冻结后，独立评估者用新场景复核。运行时只允许读取规定的传感器信号。当前 [T01](docs/HARDWARE_SPEC.md#inputs) 看固定斜俯视相机，识别的是颜色、形状与位置。[MO2](experiments/mobile_order/v2/README.md#vision)已用腕部图像读自定义平面标签并重新对准。曲面条码和真实标签仍待验证。

**移液量取体积。** 工单用 µL 或 mL 指定交付量。天平只在独立校准时提供参考，作业程序不读秤。工具停下后，液体仍可能挂壁、滴落或留在尖端。我们要研究程序能否根据压力、液面与行程的变化决定等待、补偿或拒绝。已有[双头甘油开发仿真](experiments/t03_water/v5/README.md#results)按预设物性选头。**能否用反馈降低硬件成本，同时守住精度和误放行要求，仍待配对验证。** 见[学习对照方案](docs/t03/MOBILE.md#study)。

<a id="evidence"></a>

## 已经验证了哪些能力？

2027-01-01，[PCR01 v5](experiments/pcr/v5/README.md)保留原圆头作为对照。背筋版在五组载荷下通过 30/30 组动作、屈服与疲劳筛查。连续开合暴露出横移累积，改用更深的接触位置后，两类空件各完成 24 轮并取还。所有规格暂用。

2027-01-01，[PCR01 v4](experiments/pcr/v4/README.md)用侧滑扣边固定空管肩，保留同一副夹爪。原圆头和背筋分别用相同的 33 单和五组载荷与 v3 对照。材料、带宽和装配公差仍需核实。

2027-01-01，[PCR01 v3](experiments/pcr/v3/README.md)在两类满架旁用同一夹爪取管、装卸导轨管套和撬压盖耳。33 张公开工单结局与 v2 一致，归档平均增加 37.22 秒。五组等效载荷中两组能完成开合，高载荷会导致扣不实或夹座反力超限。

2027-01-01，[PCR01 v2](experiments/pcr/v2/README.md)复跑全部 33 张公开工单，结局与 v1 一致。归档单平均增加 96.87 秒，卡盖单在 P3 提前停止。首次漏判的孔壁接触经[子步监测和复测](experiments/pcr/v2/README.md#faults)识别。

2027-01-01，[PCR01 v1](experiments/pcr/v1/README.md#results)按公开教学手册完成四管仿真。冻结后 6 次正常或断联恢复工单归档，27 次异常按预登记拦截。模拟胶图和[手册照片的数值复核](experiments/pcr/v1/README.md#read)分开报告。尚无真实扩增或仪器测量。

2027-01-01，[MO4 整室联调](experiments/mobile_order/v4/README.md)完成 628 组仿真。24 组整盒试验均出现三臂同时展开。6 组故障车获准撤离且确认清场后，后车均恢复工单。一个备用位下，1,920 张工单逐单与 H3 一致。加入抓放和等待后，48 组可完成路线比 MO3 多用 47.6% 的仿真时间。[逐组记录](experiments/mobile_order/v4/validation/comparisons.csv)

2027-01-01，[MO3 三车收臂运输](experiments/mobile_order/v3/README.md#fleet)在 48 组可完成任务中使累计仿真时长缩短 22.8%，另有 12 组持续阻塞按预期停车。[18 套耗材](experiments/mobile_order/v3/README.md#stock)在单车复测中完成跨单核对。[体积复核](experiments/mobile_order/v3_1/README.md)未选出更可靠的补偿规则，保留 C3。

[H3 备用位试验](experiments/device_handoff/v3/README.md#mixed)重跑 384 张故障单。结单数从 H2 的 82 张增加到一个备用位的 95 张、两个备用位的 96 张。只改派等待者，原设备上归属未明的工单继续隔离。

[MO2 整室三维](experiments/mobile_order/v2/README.md)在同一场景中完成移动停靠、腕部图像识别、连续接触抓放、换头与取退枪头。30 张仿真单中 12 张完成，18 张按预期停机。独立校准后的[体积学习候选](experiments/mobile_order/v2/README.md#volume)虽满足容差，但验证误差增大，保留 C3 基线。

[H2 并发调度](experiments/device_handoff/v2/README.md#compare)另用独立准备线争用 D01。相同 192 张常规单的四路累计仿真时长比 H1 减少 42.98%。混排挑战单中 115 张因前单未交权被阻塞。两项试验均未使用真机。

[H1 整单仿真](experiments/device_handoff/v1/README.md#flow)已把取件、工具、体积、称量、色标、读数和归还接在一起。2027-01-01，192 张常规单全部结单。384 张挑战单中，96 张恢复后结单，288 张按预期停机。两台本地模拟仪器分别返回八区读数与黑白参考。[四张读数修正后误差上升的工单](experiments/device_handoff/v1/index.html#compare)单独保留。运行 `.venv/bin/python -m experiments.device_handoff.v1 --matrix` 可从一个起点复测 24 种场景。

[C3 逐项优化](experiments/capabilities/v3/README.md#scores)为 95 个执行编号补充输入检查，另核对 2 种评估记录。2027-01-01，冻结后用 32 个新公开起点重跑 C2、C3，常规单均完成 256/256。另用各 512 张规划清单对照，换头次数减少 50.4%，计划总时长缩短 8.3%。96 段模拟停靠的平均偏差由 0.073 降到 0.031 mm，其中 9 段上升。常规移液绝对误差第 95 百分位由 0.594 降至 0.513 µL，[部分目标档与负漂移仍有回退](experiments/capabilities/v3/README.md#volume)。

运行 `python3 -m experiments.capabilities.v3` 执行五张示例单。用 `python3 -m experiments.capabilities.v3 DEV03 --probe` 查看许可撤销时两版的不同判断。可从[交互工作表](docs/capabilities/index.html#improve)切换每一个编号及其重复调用。

[C2 连续工单](experiments/capabilities/v2/README.md#jobs)已把 15 类、97 项能力接入空件跨站、工具与载具、虚拟体积与耗材、称量与色标、故障恢复五类仿真。2027-01-01，冻结后在 32 个新公开起点[复测](experiments/capabilities/v2/README.md#results)，常规完成 256/256 单，逐项指定故障和缺证各正确停止 3,104/3,104 单。设备第 6 帧才放行时由 0/32 提高到 32/32，模拟滞留量翻倍时由 78/128 提高到 128/128。常规移液绝对误差第 95 百分位由 0.486 升至 0.579 µL。[定位、盖件和三车接触](experiments/capabilities/v2/README.md#contact)仍有适用范围限制。

运行 `python3 -m experiments.capabilities.v2` 执行全部五张示例单。运行 `python3 -m experiments.capabilities.v2 PICK06` 查看四次交接，或在[工作能力表](docs/capabilities/index.html#execution)查单步输入与停机原因。工单依赖预先给定，尚未验证任意目标的自动编排或整室连续接触。

[C1 逐项复测](experiments/capabilities/v1/README.md)覆盖 95 个仿真动作或检查程序、2 个独立判定器。2027-01-01，入选版在 64 个新公开起点的正常调用中通过 6,208/6,208。指定异常与缺证分别拒绝 6,208/6,208。单项测试只覆盖指定输入。接到 [P0 机械模型](experiments/capabilities/v1/README.md#contact)后，C1 定位完成 36/48，保留完成 48/48 的 P0 原配准。常规虚拟移液 64/64 合格，模拟滞留量翻倍后为 41/64。

从仓库根目录运行 `python3 -m experiments.capabilities` 列出全部编号，用 `python3 -m experiments.capabilities VOL01` 看体积单位转换。可[导出观测模板或回放整单](experiments/capabilities/v1/README.md#use)。C1 复现环境为 Python 3.13.5。

[MO1 空件跨站编排](experiments/mobile_order/v1/README.md#result)使用[能力表](docs/capabilities/README.md)中 23 个命令。2027-01-01 冻结后，五组共 640 张正常模拟单，固定程序完成 161 张，增加重试完成 289 张，代理根据失败改写后完成 640 张。另有 1,024 张指定停机单全部正确拦截。靠站仅模拟单轴偏差，读码、抓放和回执是仿真信号。额外的[延迟诊断](experiments/mobile_order/release_probe.json)发现，连续六次未获许可会提前停止。

在仓库根目录运行 `python3 -m experiments.mobile_order --busy D01 --trace`，可查看[一张只给目标与约束的空件工单](experiments/mobile_order/order.json)怎样改走 D02，交回原件并核对三份结果。已在 macOS 的 Python 3.13.5 环境复核。

**主线正在解决认对物件、放稳、交付量可信和异常后不重复执行。** [固定视角分拣](experiments/t01_validation/r5/README.md#results)常规 18/18，40% 遮挡下 17/18。[固定杯纯水称量](experiments/t03_water/v3/README.md#result)48/48。[已装料分配](experiments/t03_precision/p4/README.md#results)正常组 24,998/25,000，共同偏差压力组仍有 63/200 误放行。上述能力各自验收，尚未串成移动整室工单。

**[阶段总报告](docs/status/README.md) · [四页 PDF](docs/status/report.pdf) · [离线工单查询](docs/status/index.html)**

2027-01-01，自组龙门九个分项达到公开仿真门槛。183 张验证工单中，85 张完成归还，97 张按预期停止，1 张因方销对接未完成而留在设备端。八项研究任务尚无整项最终评估通过记录，实机未验收。

| 流程 | 归还完成 | 异常拦截 | 查阅 |
|---|---:|---:|---|
| P0 领用、对接、装卸与退库 | 29/30 | 23/23 | [自组龙门](experiments/p0/diy/README.md) · [原装配](experiments/p0/v1/README.md) |
| P1 双秤复核、设备操作与换位 | 24/24 | 32/32 | [验收](experiments/p1/v1/README.md) · [工单](experiments/p1/v1/orders.csv) |
| P2 装配检查、停机恢复与跨站 | 32/32 | 42/42 | [验收](experiments/p2/v1/README.md) · [部件](experiments/p2/v1/parts.csv) · [路线](experiments/p2/v1/routes.svg) |

在冻结环境运行 `.venv/bin/python -m experiments.status`，一次核对三版判分、[任务表](docs/status/tasks.csv)与[工单台账](docs/status/orders.csv)。[原装配六个冻结分项](docs/ROADMAP.md#scores)另列，重叠能力不累加。

**[首台共用零部件与 STEP 图](library/assemblies/bench-v1.md)**　[换件复测和下一批任务](experiments/standard_parts/v1/README.md)单列开发结果，原装配冻结成绩保持不变。

## 如何查找任务、实验与器材？

[任务表](docs/ROADMAP.md#tasks) · [本地与云端](docs/ROADMAP.md#repos) · [实验索引](experiments/README.md) · [待办](TODO.md) · [归档规则](docs/README.md#filing) · [从单桌到整室的阶段图解](docs/plan/index.html)

- **项目进度**　[大小脑规划](#hl-plan) · [当前工作](#now) · [HL 选题与对照方案](docs/HL_COMPARISON.md) · [六阶段路线](docs/ROADMAP.md#system) · [首台样机](docs/transfer/README.md) · [设备接入](docs/integration/README.md)
- **任务演示**　[称量场景](#watch) · [任务拆分](#tasks) · [称量之后](#operations) · [基础操作清单](docs/OPERATIONS.md)
- **机械专项**　[偏心抓取](experiments/contact/v2/grip/README.md) · [方销对接](experiments/contact/v2/dock/README.md) · [空件取放](experiments/contact/v3/README.md) · [翻盖与回扣](experiments/contact/v7/README.md) · [三维回放](experiments/contact/v7/index.html)
- **实验室空间**　[单臂岛 v2 接触与三方案对照](experiments/multilevel/island_v2/index.html) · [三套布局与工时估算](docs/architecture/layout.html) · [多层原型](#architecture) · [三车 v3 结构对照](experiments/multilevel/v3/index.html) · [五层三维仿真](experiments/multilevel/v1/index.html) · [仓储](docs/architecture/STORAGE.md)
- **开发与选型**　[初始化](#start) · [目录说明](#docs) · [器材库](library/README.md) · [部件统一 STD-01](library/standards/README.md)

<a id="hl-plan"></a>

## 大脑和小脑怎样分工，分几步做？

现阶段只做小脑：工单由确定性程序下发，暂不接大模型。小脑是 HL 技能，负责感知、运动、接触判断和局部恢复，运行时不联网、不调用大模型。中间由一个确定性的编排器把关：校验参数与前置条件，核对证据与孔位归属，记台账。安全层独立，任何一层都不能把它关掉。将来补上大脑时，它只负责选技能和填参数，技能契约不用改。

技能只有四种结果。`done` 做完且证据齐全；`refused` 参数或前置条件不通过，一个动作都没有开始；`failed` 动作开始了，被能力程序自己的规则停下；`uncertain` 证据缺失或矛盾，结果不可信，不得入账。少给了液不算动作失败，算结果不可信，这条分界由独立判分程序守住。

首个场景是分子生物学实验室，首个参考工单是闭管 qPCR：配成后管子不再打开，扩增与读数在同一台设备内完成，不含电泳与读胶。容器默认穿刺密封，开盖降级为边界能力，只用于人送进来的原厂耗材。

| 阶段 | 交付 | 过关条件 |
|---|---|---|
| 1. 统一接口 | 技能契约、编排器、技能目录，按 QP1 包装七个技能 | 契约字段齐全，四种结果各有判据，故障注入时停在正确的一步 |
| 2. 只做小脑，跑通 QP1 | 固定工单下发器、物件台账、模拟热循环与光学设备 | 固定工单三次独立运行都给出全部孔位的结果或明确拒绝，无一例绑错孔号 |
| 3. 证明共享有用 | 同一虚拟装置上的配对实验 | 预算相同、开局未见过、至少 3 批独立开发，结论能重复 |
| 4. 跨场景试点 | 嵌入式、质检、机械臂、无人机各一个最小任务 | 每个场景按各自预先登记的标准判断 |
| 5. 实机 | 首台样机，同一技能哈希的仿真与实机对照 | 完成标定与安全审查，并获得项目所有者的明确授权 |

**[总体规划](docs/PLAN_HL.md)** · [技能层实现与故障对照](docs/SKILLS.md) · [七个技能与 24 个能力编号](docs/SKILLS.md#skills) · `python3 -m skills --catalog`

<a id="watch"></a>
<a id="先看一次称量决策"></a>

## 如何看一次固液取样与转移？

[新版移液示例](docs/t03/index.html#volume)以 200 ± 2 µL 为虚构目标，展示量程越界、耗材不符和残留漏检等风险。旧版**质量任务**单列，成绩不折算为体积精度。以模拟取水为例，机器人要向指定烧杯交付 1,000 mg，判断是否需要调整或停机。后续还要把杯子送到混匀工位并取回，将检测结果记到正确的杯号下。以下原型分别展示其中几个环节。

[打开 V5.2 三维工作站](experiments/t03_water/v5/index.html) · [观看 47 秒甘油双头对照视频](experiments/t03_water/v5/transfer.mp4) · [耗时、排废与故障报告](experiments/t03_water/v5/README.md) · [v4 对照](experiments/t03_water/v4/README.md)

选择样品和目标质量后，点击“运行仿真”。“连续演示”串联六个默认任务。甘油默认用正位移头，点击“双头对照”可比较空气置换与正位移的误差、排废和耗时。粉末专瓶关阀确认后直接归库。工具粗称与固定天平复核质量。无接触记录且低于检测阈值的异物仍可能漏检。

## 一次交付中，机器人为什么要停下来？

![仿真工作站中，主秤与独立参照的读数冲突，机器人暂停调整](experiments/t03_water/v3/preview.png)

主秤显示 1,045 mg，独立参照显示 926 mg。按主秤回吸会让原本不足的水量更少。双路复核发现冲突，停止调整。图为[纯水工作站 v3 的完整画面](experiments/t03_water/v3/README.md#watch)。这一版已把烧杯预先放在天平上。

[下载离线回放](experiments/t03_water/v3/water-station.html)，用支持 WebGL 2 的浏览器打开，点击“首轮判定”，切换“仅主秤”和“双路复核”观察差异。也可直接看[超量回吸视频](experiments/t03_water/v2/water-over.mp4)。

<a id="tasks"></a>

## 从空容器到完成交付，任务怎样拆分？

| 操作环节 | 机器人要做什么 | 怎样判断做对了 |
|---|---|---|
| T01 抓取与分拣 | 识别目标、夹取、搬运和释放 | 抓起正确物体，在指定槽内释放并持续放稳 |
| T02 精密对接 | 对准工装，修正偏心和角度误差 | 到达规定位置，能识别贴壁和卡住 |
| T05 开合盖 | 区分翻盖和旋盖，选择相应工具 | 先核对行程、避让和接触边界，再验证动作 |
| T03 体积移液 | 核对校准、来源、接收器与孔位，按体积转移 | 独立评估器确认实际新增体积，记录残留、在途和损失 |
| T03 独立校准 | 天平提供参考质量，按有依据的密度与修正换算参考体积 | 绑定工具、耗材批次、校准范围和有效期 |
| T03 称量与复核 | 等待读数稳定，按证据调整或停止 | 除了检查净质量，还要识别错杯、假重和仪表漂移 |

这是目标流程。开合盖只适用于相应容器，当前演示中的接收容器已预先就位。

<a id="operations"></a>

## 称量之后，机器人还要会做什么？

**单程取放与原件取回已有分开记录。** [观看低对比度下的原件取回](experiments/dry_handoff/v1/vision/return.mp4) · [两轮往返与误拒分析](experiments/dry_handoff/v1/README.md) · [样机选型](library/assemblies/dry-v1.md)。从[单桌小盒](docs/transfer/README.md)扩展到跨工位搬运时，还需验证设备入口、托盘锁止和允许取回的信号。

| 后续研究场景 | 要拆开的动作 | 重点检查 |
|---|---|---|
| [跨工位搬运](docs/OPERATIONS.md#handoff) | 识别容器、检查空位、放入、取回、归位 | 送对位置，取回同一件，位置被占时能停下 |
| [开合与换装](docs/OPERATIONS.md#handling) | 翻盖、旋盖、揭膜、开门、拉抽屉、锁定托盘、换工具 | 盖子没有配错，夹爪退出后再关闭，锁止状态可核对 |
| [搅拌与摇晃](docs/OPERATIONS.md#mix) | 搅拌、往复摇晃、绕圈振荡、滚动、颠倒、涡旋 | 分别验证动作、混匀程度和物料损失 |
| [多容器分配](docs/OPERATIONS.md#transfer) | 换枪头、分装、合并、逐孔加液、换液、复核浓度 | 每一管、每一孔的来源和交付量都能核对 |
| [处理与检测](docs/OPERATIONS.md#instruments) | 控温、等待、离心、过滤、磁分离、读板、成像 | 区分设备已接收和已完成，结果能追溯到样品与孔位 |

以上是研究计划。[完整操作清单与调研依据](docs/OPERATIONS.md) · [近期仿真待办](TODO.md#operations) · [T01–T08 路线图](docs/ROADMAP.md#tasks)

<a id="architecture"></a>

## 多张实验台如何组成一座实验室？

当前优先比较[移动单臂小台、固定岛加短驳、移动台配固定臂和双臂移动台](docs/architecture/mobile/README.md#choose)。建议把高频来源放在固定大台旁，低频单件从立体柜统一高度的窗口领用。先比较[整盒补给与逐单往返](docs/architecture/mobile/index.html#budget)，再用实际工单判断是否加臂或加车。以下保留固定工位与多层原型。

**[比较固定线、单臂岛和双岛](docs/architecture/layout.html)** · [现有案例、按格拣选与固定供液](docs/architecture/LAYOUT.md)

此前的固定布局把单件拣选窗、工作位和仪器入口放在同一台短臂周围。它适合用来估计短距离操作的时间。移动方案还要计算站间行驶、重新定位和锁定的时间。

**[打开单臂工作岛 v2 接触回放](experiments/multilevel/island_v2/index.html)** · [三方案同单报告](experiments/multilevel/island_v2/README.md) · [暂用规格与冲突](library/review-island-b-v2.json) · [v1 夹颈原型](experiments/multilevel/island_v1/index.html)

两只五格匣之间，短臂从两侧托起单件底座，经核验、固定供液和仪器交接后归还。15 单在两档托钩摩擦与两个步长下完成 60 条接触仿真，低摩擦 500 mL 瓶 10/10 通过。含模拟服务的平均排程为 v2 64.72 s、v1 运动学 57.52 s、三车 v3 加等待 72.21 s。最窄侧隙约 1.22 mm，装配公差待核。

**[打开三车结构改版与同工况对照](experiments/multilevel/v3/index.html)** · [v3 配对报告](experiments/multilevel/v3/README.md) · [五项暂用结构](library/review-v3.json)

改版后，三种瓶、五对层位的原位取放从 0/15 提升到 15/15。侧推后均能落座，但内衬和侧板接触仍按原判据计为碰撞。加工公差与实际承载能力待核。

**[查看 v2 三车取放、换向与交接的接触回放](experiments/multilevel/v2/index.html)** · [63 条动力学记录与干涉分析](experiments/multilevel/v2/README.md)

原尺寸下，15 条取放任务都在收叉时发生托盘支脚与转盘碰撞。转盘下移 8 mm 的对照组能完成两次交接，但加重了与横梁的重叠。尺寸仍待核对。

**[打开五层、三站、三车的交互三维原型](experiments/multilevel/v1/index.html)** · [操作与验证记录](experiments/multilevel/v1/README.md) · [暂用零件、器械和冲突说明](library/README.md)

指定起止层和瓶高，观察三台升降车如何在二层、四层接力。A 站核验，B 站取液并分配，C 站复核。选择“伸叉卡住”或“瓶体倾倒”，可直达异常时刻，查看哪些动作还能继续。

![五层格架和三台升降车，黄色托盘上的无盖瓶是本次搬运对象](experiments/multilevel/v1/preview.png)

图 1　[五层原型](experiments/multilevel/v1/README.md#use)默认设置。运动和水量使用简化模型，未验证实体装配、碰撞动力学或真实液体。

[切换 6 个交接步骤和 6 个异常案例](docs/architecture/index.html) · [多层空间、跨层取液与故障恢复设计](docs/architecture/README.md) · [原型验证计划](TODO.md#architecture)

早期三层剖面图保留供水、废液和断联等处置建议。五层原型暂未模拟这些设施。

<a id="now"></a>

## 目前在做什么？

现行计划只有一份：[大小脑与共享技能库总体规划](docs/PLAN_HL.md)（Ronge，2027-01-02）。本节以下的安排按那份计划执行，其中与它冲突的部分以那份为准。

[PCR01 的下一步](experiments/pcr/v5/README.md#limits)是复核过渡圆角、配选可行性和执行器带宽。[v5 暂用件冲突](library/review-pcr-v5.json) · [v4 暂用件冲突](library/review-pcr-v4.json) · [v3 结构冲突](library/review-pcr-v3.json) · 小量程校准仍待独立验证。[单管装配冲突](library/review-pcr-v2.json) · [原套件待核项](library/review-pcr-v1.json)

**下一步验证伸臂导向和无法自行撤离的故障车。** [MO4](experiments/mobile_order/v4/README.md#fit)使用理想滑动关节，伸到交接口时臂后端与梁前缘沿纵向还差 57 mm。需要把真实滑套、装配误差和负载纳入碰撞检查，并在故障车不能移动时保持隔离。[整室验收顺序](docs/architecture/mobile/README.md#next) · [对接、重启与计量记录](docs/status/README.md#plan)

| 工作方向 | 已有证据 | 接下来 |
|---|---|---|
| 整室与移动工作台 | [MO2](experiments/mobile_order/v2/README.md)用腕部图像完成空件往返，[MO3](experiments/mobile_order/v3/README.md)验证三车共用通道 | 按 [MO4 冲突记录](library/review-mobile-v4.json)复核导向搭接、满盒偏载和故障车救援 |
| T03 工作站 | [两种驱动](experiments/t03_water/v5/README.md)已有对照，[MO3.1](experiments/mobile_order/v3_1/README.md)按独立体积检查保留 C3 | 先测现有信号能否预测残余误差，再评估新反馈和整盒接入后的逐支核销 |
| T03 分配精度 | [P4.1](experiments/t03_precision/p4/README.md) 从工具已装料开始，正常条件下 25,000 次中有 24,998 次合格 | 检查两台参考仪表共同漂移时的误放行 |
| T01 视觉分拣 | [第五轮补充 v1 独立验证](experiments/t01_validation/r5/README.md)原图及四种干扰各 18/18，40% 遮挡 17/18 | 用开发样本检查漏检后的再次观测，保留[超时回放](experiments/t01_validation/r5/occlude40-failure.gif) |
| 抓取、对接和末端工具 | [机械专项](docs/ROADMAP.md#contact)的偏心抓取和方销对接已通过 v2 公开仿真验收，开合盖仍在开发 | 复查贴壁、退让与回扣，按原判据记录失败 |
| 规格与设备接入 | [19 项规格复核](library/standards/review.csv)及[首台装配表](library/assemblies/dry-v0.csv)已建档，均待核 | 先定指尖开度、轴速和反馈语义，再审单盒任务与模拟设备回执 |

**[按优先级查看待办与验收条件](TODO.md)** · [全部实验和版本](experiments/README.md) · [P4.1 五页报告](experiments/t03_precision/p4/output/pdf/T03-P4.pdf) · [42 个计量回放](experiments/t03_precision/p4/index.html) · [第五轮白带对比](experiments/t01_dev/r5/index.html)

<a id="自适应称量与分配测试"></a>
<a id="t03-p3"></a>
<a id="t03-p21"></a>
<a id="t03-p1"></a>

早期计量实验包括[P1 给料精度](experiments/t03_precision/README.md) · [P2.1 间歇给料](experiments/t03_precision/p2/README.md) · [P3 毫克级偏差](experiments/t03_precision/p3/README.md)。

<a id="start"></a>

## 如何初始化开发环境？

在仓库根目录执行。已验证的环境为 macOS arm64 和 Python 3.13.5。使用 Git 克隆并保留历史，部分冻结策略需按提交取回源码。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -c configs/requirements-macos-arm64.txt -e '.[test]'
.venv/bin/python -m pip check
.venv/bin/python scripts/init_workspace.py
.venv/bin/python -m pytest -q
```

[初始化脚本](scripts/init_workspace.py)只补齐本地输出目录，可以重复执行。新建实验的命令和文件模板见[实验索引](experiments/README.md#new)。其他平台可省去 macOS 依赖约束，需自行验证图形环境。T01 的[策略进程隔离](benchmark/README.md)目前依赖 macOS。

<a id="check"></a>
<a id="t01"></a>
<a id="keys"></a>

### 如何单独运行一个任务？

- **T01** 运行 `.venv/bin/labbench --seed 42` 启动窗口。参阅[键盘操作](docs/t01/README.md#keys)、[物理诊断](docs/t01/README.md#check)和[抓取记录](experiments/grip_check/README.md)。
- **T01-G、T02-D** 在根目录执行 `.venv/bin/python -m pytest -q tests/test_contact*.py`。按[复核步骤](experiments/contact/v2/README.md#run)从已归档动作重算轨迹与判分。
- **T03** 运行 `.venv/bin/python -m pytest -q tests/test_gravimetry.py tests/test_water_*.py` 检查纯水模型。查看[工作站回放](#watch)无需 Python。[工作站复现](experiments/t03_water/v3/README.md#sources)与[精度实验复现](experiments/t03_precision/p4/README.md#reproduce)分别说明所需依赖。

<a id="docs"></a>

## 文件放在哪里？

| 目录 | 内容 |
|---|---|
| [library/](library/README.md) | [选型与复核](library/standards/README.md)、[装配](library/assemblies/dry-v0.csv)、[零件](library/parts/v1.json)、[器械](library/instruments/v1.json)、[三维构件](library/models/v1.js)和[待核差异](library/review-v1.json) |
| [docs/](docs/README.md) · [assets/](assets/) | 研究方案、接口规范、原始需求和公共图片 |
| [labbench/](labbench/) · [configs/](configs/) | 仿真环境、传感器与动作接口、依赖约束 |
| [policies/](policies/README.md) · [discovery/](discovery/README.md) | 授权策略、搜索程序和每轮开发计划 |
| [benchmark/](benchmark/README.md) · [validation/](validation/) | 独立判分、隔离、回放与冻结策略验证 |
| [tests/](tests/) · [scripts/](scripts/) | 自动测试、工作区初始化和诊断工具 |
| [experiments/](experiments/README.md) | 按课题和版本归档的方案、结果、报告及回放 |
| [results/](results/README.md) | 本机生成的运行数据，按基线、开发、验证和导出分开存放 |

规划文件与后续课题的归档位置见[目录约定](docs/README.md#filing)。研究目标见[项目规范](docs/PROJECT_SPEC.md)。开始修改前先读[协作规则](AGENTS.md)及[评估边界](docs/BENCHMARK.md)。硬件操作须另行授权，详见[实物接入条件](docs/HARDWARE_SPEC.md#hardware)。
