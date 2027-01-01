# 实验室机器人基础操作清单与研究顺序

[新版工作能力表](capabilities/index.html)将本页整理为 15 类、97 项可查询动作，含[前提、完成证据、故障与优化清单](capabilities/README.md)。下文保留原有操作调研和来源。

称量完成后，机器人能否把指定容器送到另一台设备，再取回同一件？建议先在更大的仿真工作区验证定点搬运，再分别研究开合、混匀和设备交接。这样可以分清失败发生在搬运途中、设备入口，还是处理过程。

这份清单面向生物化学和分子实验中常见的器具、物料与仪器操作，按机器人需要解决的问题归类。它用于选择仿真课题。表中的验收办法是研究建议，已有成果见[路线图](ROADMAP.md#tasks)。资料查阅于 2026-12-31。

[送入设备](#handoff) · [器具与开合](#handling) · [样品与计量](#transfer) · [搅拌与摇晃](#mix) · [处理与检测](#instruments) · [研究顺序](#plan) · [来源](#sources)

<a id="handoff"></a>

## 第一版「放入机器」做到哪一步？

先把机器表示成一个有边界的目标位置。比如工作区内有称量区 A、指定接收区 B 和相似的空位 C。机器人将 A 的指定空容器放到 B，松爪并退出。即使 C 更近，也不能改放到 C。取回单独测试，避免一次往返只检查终点，漏掉中途放错位置的问题。

| 逐步增加的场景 | 新增要求 | 应能识别的失败 |
|---|---|---|
| ① 跨区放置与取回 | 扩大模拟空间，给出容器和目的地。检查身份、支撑范围、释放、持续稳定与夹爪退出 | 拿错、跨边、掉落、碰撞、未松手。目标被占时应停止并报告，单列拒绝结果 |
| ② 对准设备入口 | 加入开口、托盘或限位槽，按任务检查插入深度和方向 | 贴壁、卡住、悬空、只到入口 |
| ③ 打开和关闭设备 | 加入门、抽屉、夹扣和状态反馈 | 未完全打开就进入、夹爪未退出就关门、未锁好 |
| ④ 交接与取回 | 用模拟设备分别报告已接收、运行中、已完成、允许取回 | 把命令已发送当作处理完成、取错件、无响应后重复启动 |

第一版只做第 ① 项。记录落点误差（mm）、用时（s）、放稳率、错放率和碰撞次数，去程、回程分别统计。开发前约定目标边界、稳定时长和超时条件。扩大空间需单独评审工作台配置，保留[原工作台的行程限制](HARDWARE_SPEC.md#axes)、T01-dev-1 判据和冻结策略。

分层依据是[器具搬运接口][move]对目标槽位和设备可达性的区分，以及 [SiLA 标准][sila]对设备命令与属性的区分。四个阶段是本项目的建议。

<a id="handling"></a>

## 移动容器之前和之后，还要会哪些动作？

| 基础操作 | 适用对象与动作 | 仿真中怎样验收 |
|---|---|---|
| 身份与方向核对 | [读条码、核对管号][cap]，识别板的方向、架位和孔位 | 打乱顺序或旋转孔板后仍找对目标。标识不可读时报告不确定 |
| 抓放与暂存 | 夹取、抬升、跨区搬运、归位、[堆叠与拆垛][bench] | 逐件核对去向，检查是否带起相邻件或碰倒下层 |
| 插拔与对接 | 管进出管架、板落座、工具装卸、切换工位 | 核对落座深度、工具身份和连接状态，换装后复核坐标 |
| 开盖与复盖 | 翻开连体盖、[提放独立板盖][move]、[旋松和旋紧管盖][cap] | 分别看角度、盖子归属和旋合状态。能发现串盖、歪盖、未扣紧 |
| 封膜与揭膜 | [封板、揭除覆盖膜][seal]，回收废膜 | 开放区域与任务一致，识别残膜、破损和误揭 |
| 开门与锁止 | 推拉抽屉、开关舱门、按压或释放[托盘锁扣][shake] | 分开核对门位和锁止信号，受阻时停止 |
| 耗材与清场 | [装卸枪头][tips]、补充空架、分流废料、[清洗器具][xdl] | 已用与未用状态可追踪，废位已满能停机。模拟残留单独计量 |

<a id="transfer"></a>

## 除了按质量交付，还要研究哪些分配任务？

| 基础操作 | 主要变量 | 仿真中怎样验收 |
|---|---|---|
| 探测与取样 | [液面、吸取、排出][liquid]，以及[颗粒取样与排余](../experiments/t03_water/v4/README.md#media) | 核对来源和实际取出量，区分空吸、残留、途中损失与未排尽 |
| 体积移液 | [按 µL 验收](t03/VOLUME.md)，记录接收器、校准版本、压力与液面 | 执行端不读秤，独立评估者核对器内实际新增体积 |
| 体积校准 | 校准侧读取天平，按有依据的密度与条件确定参考体积 | 检查量程、工具、耗材、偏差与有效期 |
| 独立称量 | 去皮、读稳、补加、回吸、独立复核 | 明确指定质量的工单按 mg 或 g 验收。保留[仪表冲突](../experiments/t03_precision/p4/README.md#results) |
| 分装与合并 | [一对多分装、多对一汇集][multi]、逐孔转移 | 每个目标分别核对身份、净量和来源，检查漏孔、重加、错孔。总量正确也可能分错 |
| 换液与清洗 | [移出液体、补液和洗板][wash] | 分别记录移出量、残留量和保留部分的损失，核对废液去向 |
| 配液与浓度复核 | T07 研究溶解、稀释、定容、混匀和独立读数 | 分开报告配比偏差、空间不均和测量偏差，追溯到对应容器 |

<a id="mix"></a>

## 搅拌、摇晃和颠倒为什么分开研究？

搅拌主要移动容器内的工具，摇晃主要移动容器或承载平台，颠倒还要改变容器朝向。当前 [XYZ 平行夹爪](HARDWARE_SPEC.md#axes)只有直线运动和夹爪开合。优先用空容器研究平面往复与画圆，翻转需要另配转轴或模拟专用设备。

| 动作 | 谁在运动 | 首先观察什么 |
|---|---|---|
| 机械搅拌、磁力搅拌 | [搅拌桨或容器内的搅拌子][stir] | 工具碰壁、停转或搅拌子失去跟随 |
| 水平往复、轨道振荡 | 夹爪或[振荡台][shake]带动容器往返或绕圈 | 实际轨迹、滑移、掉落和溅出 |
| 摇摆、滚动、颠倒 | 摇床倾斜、滚轴带动管体或[整管翻转][invert] | 姿态范围、固定状态、盖子松脱和泄漏 |
| 涡旋混匀 | 管底或支架在[涡旋设备][motion]上运动 | 容器是否持续接触支点，偏离后能否停止 |
| 移液混匀 | [移液工具反复吸排][liquid]，容器固定 | 空吸、气泡、残留和净量变化 |

**动作完成和内容物混匀分别评分。** 第二阶段可用虚拟色标表示不同组分，独立评估者比较多个区域的色标浓度差，记录达到预设均匀程度所需的时间和物料损失。可另设沉降后重新分散的场景。策略只看授权传感器，内部浓度场仅供评估。计时结束或轨迹完成不能证明已混匀，模型与阈值还需验证。

<a id="instruments"></a>

## 哪些操作由仪器承担，机器人如何核对？

设备类任务先用模拟接口，机械臂负责送取和核对身份。下表中的功能按需选择，各自独立验收。不同仪器提供的状态信号需逐台确认。

| 操作类别 | 可纳入的基础操作 | 机器人应核对的证据 |
|---|---|---|
| 温度与时间 | [加热、冷却、恒温][temp]、[计时等待][wait]、[温度循环][cycle] | 区分设定值、实测值和保持时间，传感器失效单列 |
| 分离与回收 | [离心][bench]、[静置分层、过滤][xdl]、[磁分离][mag] | 核对工位、器具和保留部分。被动磁架没有运行完成信号，效果需要另外观测 |
| 光学与图像检测 | [吸光度、荧光、发光和成像][spark] | [读板结果][reader]与板号、孔位和方向一致，缺失值不能记成零 |
| 理化测量 | [pH、电导率、温度][metro]和称量 | 读数带样品身份、单位、时间与校准状态，识别越量程或读数漂移 |
| 调度与恢复 | 预约工位、核对[设备状态][sila]、等待、暂停、恢复、归档 | 忙碌、断联或超时后能查清上次动作，避免重复交付。状态无法确认时停机 |

<a id="plan"></a>

## 哪些研究最值得先做？

| 建议顺序 | 解决的问题 | 开始下一步前需要的证据 |
|---|---|---|
| 近期，T01 搬运与 T06 工位定位 | 改变起点、目的地和间距后，还能拿对、放稳、取回吗？ | 空容器跨区回放，包含相似位置、占位和拒绝案例。可与 T03 独立推进 |
| 近期，T04 与 T05 分开验证 | 原夹爪能否稳定摇晃？开合需要什么工具？ | 空件往复与绕圈记录、独立的盖子与门锁状态检查。旋盖与翻盖分开验收 |
| 随后，T02、T03 与 T04 | 加入入口约束、多容器分配及模拟内容物后，错误在哪里发生？ | 分别核对落座、逐件交付、混匀和损失，保留动作正确但结果错误的案例 |
| 组合阶段，T07 与 T08 | 能否复核最终配比，把结果对应到原容器，并从中断中恢复？ | 模拟设备回执、读数、容器身份与操作历史逐项对齐 |

多层工位、跨层取液和意外倾倒的处置见[多层实验室设计](architecture/README.md)与[交接示意图](architecture/index.html)。具体分工见[待办清单](../TODO.md#operations)。所有扩展先用空件和虚拟物料。实物接入仍按[独立审查与授权要求](HARDWARE_SPEC.md#hardware)执行。

<a id="sources"></a>

## 资料来源与适用范围

- 项目范围见 [PROJECT_BRIEF.md 第 5 节](sources/PROJECT_BRIEF.md)、[HARDWARE_SPEC.md](HARDWARE_SPEC.md)、[ROADMAP.md](ROADMAP.md) 和 [T03 v4 README.md](../experiments/t03_water/v4/README.md#limits)。
- 设备接口与通用操作参考 [SiLA Standards][sila]、[XDL Steps Overview][xdl]。
- 器具搬运与开合参考 [Opentrons Moving Labware][move]、[Hamilton LabElite I.D. Capper][cap]、[Agilent BenchCel][bench]、[Azenta 封膜与揭膜][seal]。
- 移液参考 Opentrons 的 [Pipette Tips][tips]、[Liquid Control][liquid] 和 [Complex Commands][multi]。
- 混匀与温控参考 [IKA 磁力与机械搅拌][stir]、[Thermo Fisher 振荡类型][motion]、[HulaMixer 产品说明第 1 页][invert]、Opentrons 的 [Heater-Shaker][shake]、[Temperature Module][temp]、[Thermocycler][cycle] 和 [Utility Commands][wait]。
- 分离和读数参考 [Tecan 洗板机比较][wash]、[Magnetic Block][mag]、[Absorbance Plate Reader][reader]、[Tecan Spark][spark] 和 [Metrohm Eco TitrIC flex 第 4 页][metro]。

[stir]: https://www.ika.com/en/Knowledge-Center/Knowledge-Base-ckb/Choosing-the-Right-Mixer-Magnetic-vs-Overhead-Stirring-Explained-ckbb-341.html
[cycle]: https://docs.opentrons.com/python-api/modules/thermocycler/
[sila]: https://sila-standard.com/standards/
[xdl]: https://croningroup.gitlab.io/chemputer/xdl/standard/steps_overview.html
[move]: https://docs.opentrons.com/python-api/moving-labware/
[cap]: https://www.hamiltoncompany.com/capping-decapping/labelite-i-d-capper
[bench]: https://www.agilent.com/en/product/automated-liquid-handling/automated-liquid-handling-platforms/benchcel-workstation
[seal]: https://www.azenta.com/learning-center/resources/automate-microplate-sealing-peeling-with-a4s-xpeel
[tips]: https://docs.opentrons.com/python-api/building-block-commands/pipette-tips/
[liquid]: https://docs.opentrons.com/python-api/building-block-commands/liquids/
[multi]: https://docs.opentrons.com/python-api/complex-commands/
[motion]: https://www.thermofisher.com/us/en/home/life-science/lab-equipment/lab-shakers/specialty-lab-shakers/features.html
[invert]: https://documents.thermofisher.com/TFS-Assets/LSG/brochures/HulaMixer-Sample-Mixer-flyer.pdf#page=1
[shake]: https://docs.opentrons.com/python-api/modules/heater-shaker/
[temp]: https://docs.opentrons.com/python-api/modules/temperature-module/
[wait]: https://docs.opentrons.com/python-api/building-block-commands/utilities/
[wash]: https://lifesciences.tecan.com/microplate-washer-comparison
[mag]: https://docs.opentrons.com/python-api/modules/magnetic-block/
[reader]: https://docs.opentrons.com/python-api/modules/absorbance-plate-reader/
[spark]: https://www.tecan.com/spark-overview
[metro]: https://www.metrohm.com/content/dam/metrohm/shared/documents/brochures/8000/80005300EN.pdf#page=4
