# 实验室机器人工作能力表 · 从工单目标拆到 97 项可核对的动作

人或上层程序确定目标、先后约束和验收条件。机器人在工单允许的范围内选择动作、核对证据、处理例外。**15 类、97 个编号都已接入可运行的仿真工单。** 每个编号都可查常规执行、故障、缺证和关键观测值。这里区分原始资料、C1 单项试验、C2 连续工单和[首轮移动工单 MO1](../../experiments/mobile_order/v1/PROTOCOL.md)。硬件未验收。

[H1 一张工单串联各类能力](../../experiments/device_handoff/v1/README.md#flow)在常规路径调用 91 个编号，卡滞隔离路径补充 6 个 ERR 编号。[逐步回放](../../experiments/device_handoff/v1/index.html)可查看 576 张验证单。

[交互工作表与工单回放](index.html) · [C3 逐项优化](#c3) · [97 项对照](../../experiments/capabilities/v3/validation/actions.csv) · [C2 连续工单](#c2) · [逐项执行](../../experiments/capabilities/v2/coverage.csv) · [观测分布](../../experiments/capabilities/v2/measurements.csv) · [C1 参数](../../experiments/capabilities/v1/parameters.csv) · [C1 结果](#c1) · [逐项工作表 CSV](actions.csv) · [能力总览](#groups) · [编排示例](#order) · [移液与校准](#volume) · [异常与优化](#tests) · [资料与依据](#sources)

<a id="c3"></a>

## 逐项优化后怎样查看同一观测下的两版判断？

打开[逐项对照](index.html#improve)，选择动作编号和该动作在工单里的调用次序。展开对照可以核对改动字段和拦截原因。在仓库根目录运行 `python3 -m experiments.capabilities.v3` 执行五张常规示例单，运行 `python3 -m experiments.capabilities.v3 PICK06 --probe` 复核同一件物品四次交接时的占位冲突。

2027-01-01，[C3 逐项复测](../../experiments/capabilities/v3/README.md#checks)给 95 个执行编号补充观测检查，另核对 VOL07、MIX06 两类评估记录。原有判据不变。每个编号另加一种已知矛盾，逐次配对回放 5,280 次，其中有 4,119 种不同的编号与输入组合。单步回放不能替代整单停机验证。

[按编号看改动](../../experiments/capabilities/v3/README.md#actions) · [工具、排程、停靠和移液配对明细](../../experiments/capabilities/v3/paired.csv) · [分档误差与回退](../../experiments/capabilities/v3/README.md#volume)

<a id="c2"></a>

## 怎样回放 C2 原工单并核对后续动作？

在仓库根目录运行 `python3 -m experiments.capabilities.v2` 执行五张示例单。追加编号如 `PICK06` 可核对四次交接。用 `--fault OPEN02` 模拟抽屉受阻，用 `--missing TIP04` 查看回收证据缺失时保留的现场。详见[运行说明](../../experiments/capabilities/v2/README.md#use)。

2027-01-01，[C2 复测](../../experiments/capabilities/v2/README.md#results)在 32 个新公开起点完成 256/256 张常规单。指定故障与缺证各正确拦截 3,104/3,104 张。设备第 6 帧放行时完成 32/32 张，虚拟滞留量翻倍时完成 128/128 张。常规组体积绝对误差第 95 百分位由 0.486 升到 0.579 µL。每个编号只覆盖预定场景与一组反例，不能推断所有失效模式都已解决。

[五类工单](../../experiments/capabilities/v2/README.md#jobs)包含空件跨站 45 项、工具与载具 12 项、虚拟体积和耗材 23 项、称量与色标 11 项、隔离和重启 6 项。工作站在每步保留动作结果，部分环节使用模拟传感器、数值账本或合成图案。独立接触模型的[盖件、三车和定位限制](../../experiments/capabilities/v2/README.md#contact)继续保留。

<a id="c1"></a>

## C1 单项试验提供哪些基线？

2027-01-01 的 [C1 报告](../../experiments/capabilities/v1/README.md)逐项给出了输入、返回值、固定条件、异常和缺证记录。入选版在 64 个新起点中通过全部预设单元用例。按[串联记录](../../experiments/capabilities/v1/README.md#jobs)，模拟滞留量翻倍后有 23/64 单超差，放行迟至第 6 帧时有 64/64 单在第 4 帧停下。

[机构复核](../../experiments/capabilities/v1/compatibility.csv)保留 P0 原定位、开合盖力限冲突和三车侧推失败。可在仓库根目录用 `python3 -m experiments.capabilities` 列出编号，按[本地示例](../../experiments/capabilities/v1/README.md#use)修改观测并重跑。下方的证据分级保留 C1 之前的基线，便于区分既有任务与本轮新增的测试。

<a id="groups"></a>

## C1 之前，原表里的各项证据覆盖到哪一步？

[actions.csv](actions.csv) 以 2027-01-01 的整室初版 `9eee1b3` 及[体积任务预案](../t03/VOLUME.md)为依据。每行对应一个可单独检查的动作或判断。**29 项有局部仿真分项记录，13 项有开发试验，11 项只有接口示例，44 项待验证。** 这些数字统计动作条目。同一次试验可能覆盖多行，不能相加计算实验次数或整机完成率。

| 大项和编号 | 要拆开检查的内容 | 已有依据与缺口 |
|---|---|---|
| 工单与资源 PLAN01–05 | 接单、预留、装配核对、选工具、排顺序 | [P2](../../experiments/p2/v1/README.md#parts)核过模拟装配。并发工单还需验证资源竞争 |
| 站间移动 NAV01–05 | 行驶、靠站、收臂、离站、净空 | [龙门绕障](../../experiments/p2/v1/README.md#routes)从已夹盒开始。移动底盘需要另验转向与制停 |
| 定位与身份 ID01–07 | 认站、认件、空位、定位、补拍、孔位、移位 | [固定图像分拣](../../experiments/t01_validation/r5/README.md#results)遮挡组 17/18。腕部读瓶码待验 |
| 抓放 PICK01–08 | 夹持、抬离、转移、落座、退出、复核、承托、拆垛 | [DH1 空盒](../../experiments/dry_handoff/v1/README.md#results)往返 90/90。[固定岛底座](../../experiments/multilevel/island_v2/README.md#contact)仅为结构开发 |
| 对接与换装 DOCK01–06 | 找基准、探入、退出、归槽、换头、重核工具中心 | [自组 P0](../../experiments/p0/diy/README.md#results)方销完成 317/320。快换机构尚需独立测试 |
| 库存 STORE01–05 | 登记、选格、出匣、跨层、盘点 | [三车 v3](../../experiments/multilevel/v3/README.md#results)原位通过 15/15，侧推组已落座，新增接触仍未过原判据 |
| 开合 OPEN01–09 | 门、屉、连体盖、独立盖、旋盖与膜 | [P1](../../experiments/p1/v1/README.md#flow)覆盖模拟门屉和空管翻盖，未验旋盖与密封 |
| 耗材 TIP01–07 | 领盒、预留孔、装卸接触件、回收、残留 | [V5.2](../../experiments/t03_water/v5/README.md#safety)能拦截部分错头和错批，低于检测限的异物 6/6 误放行 |
| 体积校准 CAL01–04 | 绑定工具、采集参考质量、换算、发布版本 | [校准预案](../t03/VOLUME.md#calibration)要求适用范围和不确定度记录 |
| 按体积移液 VOL01–11 | 目标、量程、液面、吸取、转移、排出、验收与多容器 | [体积验收](../t03/VOLUME.md#accept)单独立项。固定供给只做过对位与模拟服务 |
| 称量与颗粒 MASS01–05 | 去皮、读稳、质量复核、取料和给料 | [P4.1](../../experiments/t03_precision/p4/README.md#results)只覆盖已装料交付，共同偏差压力组有 63/200 误放行 |
| 混匀与效果 MIX01–07 | 搅拌、振荡、翻转、涡旋、工具动作、均匀性和配比 | [原动作清单](../OPERATIONS.md#mix)提出虚拟色标评估。运动完成不能证明均匀 |
| 设备 DEV01–08 | 接收、完成、放行、时温、仪器状态和读数归属 | [P2](../../experiments/p2/v1/README.md#resume)验证模拟回执。[读数文件](../integration/mobile/example.json)为虚构示例 |
| 归还与结果 LOG01–04 | 实物归还、原始文件、外部确认、结单 | [J17](../integration/mobile/README.md#result)列出两类回执。外部写入仍待联调 |
| 异常 ERR01–06 | 停止、现场复核、补记、隔离、卡滞、授权重排 | [P2](../../experiments/p2/v1/README.md#resume)验证过查询原动作，停机后移动现场仍待验证 |

**读表方法。** 按 `group` 找工作类别，按 `id` 关联日志。编号稳定，序号不代表执行顺序。`task` 对应主要研究方向，SYS 表示跨任务共用。`requires` 是动作前必须满足的条件，`success` 是目标证据，`fault` 规定发现例外时的处理，`improve` 给出下一次对照方向。判断现阶段做到哪一步，要一起读 `status`、`scope` 和 `source`。来源路径从本目录起算，待验证行指向设计依据。

仿真分项仅说明原测试覆盖了该环节，结果可能包含失败。开发试验限于调试、结构复验或信号注入。接口示例只说明字段或记录能表达什么。待验证表示本表未找到对应范围内的执行证据。所有硬件规格暂用，单项结果不自动授予组合执行权限。

<a id="order"></a>

## 给出目标后，程序如何选择下一步？

[首轮结果](../../experiments/mobile_order/v1/README.md#result)与[可修改工单](../../experiments/mobile_order/order.json)可独立复跑。以空架为例。上层指定原位 S、空件号、两项虚拟服务、各自的候选工位和先后关系，并要求原件回 S、每项结果各归档一次。若大台 W 的核对必须先于设备 D 的读数，程序可生成下列行程。站号、方向和次数随工单变化。

| 决策点 | 可复用动作 | 允许继续的依据 |
|---|---|---|
| 接单与取件 | PLAN01、PLAN02，到 S 执行 NAV01、NAV02 和 ID01 | 工单有效、原位及随车槽已预留、已锁定且站号一致 |
| 从原位转到车 | ID02、ID03，依次执行 PICK01–06 | 取对空件，车位可用，原位已空，交接后受支撑 |
| 去一个待办站 | NAV03、NAV04、NAV01、NAV02、ID01 | 先收臂锁载。只选先决条件已满足且允许该服务的站，忙时可换合格站 |
| 移入与交出 | ID02、ID03、PICK01–06、DEV01 | 从车到站，落稳且退出。一个服务只发起一次 |
| 等待与取回 | DEV02、LOG02、DEV03，再用 ID02、ID03、PICK01–06 | 完成回执匹配，先存原结果，获准后才从站回车 |
| 下一站或归还 | 重用站间移动和交接动作，回 S 后执行 LOG01 | 全部服务已办，原件回原位并核销 |
| 结单 | 每个服务各查一次 LOG03，缺确认时按原键复查，最后 LOG04 | 归还与结果两类证据均齐全，且无未决动作 |

[MO1 的 23 个命令](../../experiments/mobile_order/v1/API.md)包含 ERR01 主动停止。MO1 用消息模拟工件码、锁定、抓放和结果，靠站只模拟一个方向的偏差。接收确认丢失时，先用 ID01、ID02 复核，再用 DEV02 查询原动作。ERR02、ERR03 描述更一般的恢复能力，未额外增加 MO1 命令。组合试验按[自身预案](../../experiments/mobile_order/v1/PROTOCOL.md#score)单独计分，不改变本表原证据等级。

接入真实动作前，执行器还需要检查物件移动权、允许接近的范围、工具状态和保护信号。每次调用都应记录工单号、动作实例号、能力编号、输入对象、站点、开始与结束时间、观测来源、结果及停止原因。同一能力在两站调用须用不同实例号。网络重查则沿用原实例号。

<a id="volume"></a>

## 移液、校准和称量怎么区分？

| 请求 | 目标与检查方式 | 天平的角色 |
|---|---|---|
| VOL 移液 | 来源、接收器和孔位明确，以 µL 给出目标和容差。执行端读取有效校准版本、工具状态和允许的作业传感器 | 移液时不读秤。仿真结束后，独立评估者按指定接收器内实际新增体积判定 |
| CAL 体积校准 | 独立校准单将工具、耗材、通道与适用条件绑定，发布有效区间和版本 | 校准人员使用天平建立参考量。缺少密度或温度依据时不能单凭质量推断体积 |
| MASS 称量 | 按 mg 或 g 验收质量，可单独核对空件或惰性颗粒 | 此处质量本身是目标，历史质量成绩保留原单位与判据 |

体积评估 VOL07 只供独立评估者使用。不能让策略读取真实交付体积，也不能把行程指令当成测量值。无独立观测时，实测栏留空。[静态接口检查](../t03/VOLUME.md#example)已验证移液端可在无秤时作出决定。下一轮要复核[去掉后台秤读数后整段动作序列是否不变](../t03/VOLUME.md#study)，再比较不同工具与耗材批次。

<a id="tests"></a>

## 小实验按什么顺序做，怎样识别进步？

| 负责人和交付顺序 | 只改变什么 | 同时保留哪些失败与代价 |
|---|---|---|
| 调度先测替代工位 | 改候选站、占用或依赖，保持目标不变 | 漏项、重复、越权、无法结单，另报等待和路程 |
| 视觉和控制再测接近 | 分开改变靠站偏差、读码缺失、错件与目标占位 | 正常拒绝、错误放行、补拍次数、残余偏差与用时 |
| 设备和数据测重启 | 分开移除接收回执、释放许可、外部确认 | 是否重复执行，错误结单，最后位置与控制权能否重建 |
| 工具组测换装与回收 | 改盒型、耗材孔、锁止、落箱和满位信号 | 漏装、退头不明、误用旧件、未入账和停机时长 |
| 计量组单独测体积 | 对照驱动、物性、耗材与校准版本，禁止运行时读秤 | 逐组体积偏差、重复性、拒绝、超时、误放行和损耗 |
| 评估组最后验组合 | 对空件工单增加依赖或站点，另测虚拟色标与读数归属 | 分开报告动作完成、结果合格与证据齐全，保留缺测 |

启发式学习优先针对已复现的失败修改程序。先登记场景、预算和判据，按同一批开发输入比较固定规则、只调参数和改写规则。冻结程序及散列后才用新场景验证。正常完成、指定拦截和误拒分别报告。提前停止不能证明后续保护有效。具体分组见[学习对照设计](../HL_COMPARISON.md#study)。

<a id="sources"></a>

## 原始清单、实验和开源设计参考

[C3 预登记](../../experiments/capabilities/v3/PROTOCOL.md) · [C3 报告](../../experiments/capabilities/v3/README.md) · [验证汇总](../../experiments/capabilities/v3/validation/report.json)

[C2 预登记](../../experiments/capabilities/v2/PROTOCOL.md) · [C2 报告](../../experiments/capabilities/v2/README.md) · [逐单汇总](../../experiments/capabilities/v2/validation/report.json) · [体积分档](../../experiments/capabilities/v2/volumes.csv)

[C1 预登记](../../experiments/capabilities/v1/PROTOCOL.md) · [C1 报告](../../experiments/capabilities/v1/README.md) · [参数明细](../../experiments/capabilities/v1/parameters.csv) · [机构复核](../../experiments/capabilities/v1/compatibility.csv)

- [原始操作分类 OPERATIONS.md](../OPERATIONS.md#sources)保留各厂商器具与自动化设备的原链接。[REFERENCES.md](../REFERENCES.md#automation)记录开源项目核查时的提交、许可和依赖，以下只借鉴接口划分。
- [LabOP](https://github.com/Bioprotocols/labop#protocol-execution)将计划和每次执行的记录分开，可用于区分能力编号与调用实例。[OR-Tools 作业排程](https://developers.google.com/optimization/scheduling/job_shop)说明先后约束和设备互斥，适合 PLAN 类的排程检查。
- [Opentrons 器具移动](https://docs.opentrons.com/python-api/moving-labware/)与[枪头跟踪](https://docs.opentrons.com/python-api/building-block-commands/pipette-tips/)分别支持把目标位置和耗材状态单列。[PyLabRobot 的设备接口核查](../REFERENCES.md#automation)可供区分通用能力与设备驱动。
- [动作表 actions.csv](actions.csv) · [原分项任务表 tasks.csv](../status/tasks.csv) · [整室设计 README.md](../architecture/mobile/README.md) · [体积预案 VOLUME.md](../t03/VOLUME.md) · [耗材规划 MOBILE.md](../t03/MOBILE.md) · [设备回执 README.md](../integration/mobile/README.md) · [MO1 接口 API.md](../../experiments/mobile_order/v1/API.md)
