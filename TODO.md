# LabBench-HL 待办清单与验收条件

2027-01-02 · [整室规划](docs/architecture/mobile/README.md)已完成[三车、三臂和主备读数位联调](experiments/mobile_order/v4/README.md)。[PCR01 数字工单](experiments/pcr/v1/README.md)已完成四管教学场景。[v2 单管机构](experiments/pcr/v2/README.md)已完成空管接触和异常复测。[v3 满架与夹爪](experiments/pcr/v3/README.md)已验证标称间距、导轨管套及带载开合。[v4 扣边和背筋](experiments/pcr/v4/README.md)已比较实体抗拔与弹性响应，[v5](experiments/pcr/v5/README.md)补测强度、公差和延迟。[v6](experiments/pcr/v6/README.md)已仿真移位、磨损和驱动响应。下一步核对实机记录、体积校准和故障车救援。仅安排设计、仿真和资料评审。

[任务成绩与适用范围](docs/ROADMAP.md#scores) · [归档规则](docs/README.md#filing) · [首批交付](#first) · [STD-01](#standards) · [当前工作](#now) · [基础动作之后](#operations) · [多层实验室](#architecture) · [联调顺序](#next) · [已完成](#done) · [依据](#sources) · [返回场景](README.md#watch)

<a id="first"></a>

## 下一轮先交付什么？

- [x] [15 类、97 项工作能力](docs/capabilities/README.md)已拆分。[MO1 冻结对照](experiments/mobile_order/v1/README.md)验证了单空件、23 类模拟命令和故障停机。真实抓取、识别与外部写入未联调。
- [x] [C1 单元试验](experiments/capabilities/v1/README.md)逐项覆盖 97 个编号，已归档[参数表](experiments/capabilities/v1/parameters.csv)、配对原始记录和[机构复核表](experiments/capabilities/v1/compatibility.csv)。单项成绩与整机接触分开。
- [x] [体积校准接口](docs/t03/VOLUME.md#example)将秤读数留在校准侧。[C1 虚拟工单](experiments/capabilities/v1/README.md#volume)在 ±2 µL 条件下常规 64/64，模拟滞留量翻倍为 41/64。真实精度待验。
- [x] [C2 连续工单](experiments/capabilities/v2/README.md#results)覆盖 97 个编号。正常组 256/256 完成，第 6 帧明确放行后 32/32 取回，超出查询期限 64/64 停机。每个编号的故障和缺证结果见[执行表](experiments/capabilities/v2/coverage.csv)。
- [x] [C2 虚拟体积](experiments/capabilities/v2/README.md#volume)按四档体积分组，滞留量翻倍从 78/128 提升至 128/128。常规组虽全部合格，四档绝对误差的第 95 百分位均有回退。
- [x] [C3 逐项对照](experiments/capabilities/v3/README.md#checks)覆盖 95 项动作输入与 2 项评估记录，附加回放包含同一动作在工单内的重复调用。另已比较工具切换、计划总时长、停靠偏差、四档体积和两个方向的信号漂移。
- [x] [H1 八区色标工单](experiments/device_handoff/v1/README.md)串联从取件到归还入账的 91 个编号，另测 6 个隔离与恢复编号。192 张常规单、384 张挑战单均符合预期。
- [x] [H2 共享读数台](experiments/device_handoff/v2/README.md)完成两、三、四路并发和断联验证。[MO2 移动工作台](experiments/mobile_order/v2/README.md)已接入腕部渲染、连续抓放、换头、耗材和独立校准后的体积搜索。
- [x] [H3 备用位对照](experiments/device_handoff/v3/README.md)已逐项核对 115 张受阻单的去向。[MO3 三车对照](experiments/mobile_order/v3/README.md)验证 60 对运输场景、18 套耗材和 1,024 组体积输入。[MO3.1](experiments/mobile_order/v3_1/README.md)另用 4,096 组输入确认保留 C3。
- [x] [MO4 共享时钟](experiments/mobile_order/v4/index.html)完成三车运输、伸臂抓放、整盒换手和主备仪器联调。628 组通过预登记检查，停机与未入场工单单列。[逐单结果](experiments/mobile_order/v4/validation/orders.csv)
- [x] [PCR01 v6 工装定位与连续开合](experiments/pcr/v6/index.html)完成两轮冻结，首轮卡轨漏报隔离，修订版已完成同单和独立整批验证。[结果](experiments/pcr/v6/validation/report.json) · [原圆头失败与限制](experiments/pcr/v6/README.md#drive)

- [x] [PCR01 v5 夹爪和管套](experiments/pcr/v5/index.html)已完成同单、同载荷对照，保留失抓、后止挡干涉及修正复测记录。[冻结结果](experiments/pcr/v5/validation/report.json) · [复测](experiments/pcr/v5/README.md#recheck)

- [x] [PCR01 v4 侧滑扣边和弹性凸起](experiments/pcr/v4/index.html)保留原圆头、背筋两套轨迹，完成同单对照、静载卸力、撤掉扣边的反例和通用工装检查。[结果](experiments/pcr/v4/validation/report.json) · [零件清单](library/parts/pcr-v4.csv)

- [x] [PCR01 v3 满架和通用夹爪](experiments/pcr/v3/index.html)完成两类满架检查、导轨管套进退、五组载荷和八类通用动作测试。[同单对比](experiments/pcr/v3/validation/comparison.csv) · [异常记录](experiments/pcr/v3/validation/probes.csv)

- [x] [PCR01 v2 空管接触](experiments/pcr/v2/index.html)已完成两类管的单管抓放、撤爪后定位和两轮开合。[同单验证](experiments/pcr/v2/validation/comparison.csv) · [偏位碰壁复测](experiments/pcr/v2/README.md#faults)
- [ ] [PCR01 结构待核](library/review-pcr-v6.json)机械维护者复核过渡圆角、5 μm 配选窗口和磨损系数。控制维护者比对实测驱动响应、饱和与硬停止通道。视觉维护者复核基准可见性。仿真维护者补齐外壳和运输振动。[v5 遗留项](library/review-pcr-v5.json) · [v4 遗留项](library/review-pcr-v4.json) · [v3 遗留项](library/review-pcr-v3.json) · [v2 遗留项](library/review-pcr-v2.json)
- [x] [PCR01 四管教学仿真](experiments/pcr/v1/index.html)接入三车及四工位。已完成[试剂和管架清单](library/assemblies/pcr-v1.json)、[动作映射](experiments/pcr/v1/actions.csv)以及[归档与异常验证](experiments/pcr/v1/README.md#results)。
- [ ] 机构负责人按[暂用件复核记录](library/review-pcr-v1.json)用空管仿真验证管架定位、盖扣和夹指扫掠，计量负责人独立检查小体积档。验收时单列夹持失败、误封、体积误差和缺证停机。
- [ ] 机械负责人在下一轮增加真实滑套和导向，先处理[纵向相差 57 mm、开口和立柱冲突](library/review-mobile-v4.json)。复用 MO4 同单，另测满盒偏载、开口公差和撤离途中失驱，报告碰撞、滑移、隔离和工单去向。
- [ ] 集成负责人验证不可移动故障车的救援与交权。缺少救援、清场或物件证据时不得继续，已启动动作不得迁移。
- [ ] 计量负责人在独立开发组评估响应与松弛信号能否预测残余误差。
- [ ] 计量负责人另取开发样本改变参考噪声和通道相对漂移，复核[四张修正后误差上升的记录](experiments/device_handoff/v1/index.html#compare)。
- [ ] 计量负责人按[分档回退记录](experiments/capabilities/v3/README.md#volume)另设开发组，优先检查常规 150 µL、滞留翻倍 350 和 420 µL、负漂移。导航负责人从[逐次明细](experiments/capabilities/v3/paired.csv)复核 9 段偏差上升的停靠。集成负责人用独立故障类型复测连续交接、并发和断联重启。
- [ ] [机构复核](experiments/capabilities/v2/README.md#contact)保留 P0 原定位及 12 次换用配准程序后的拒绝。机构负责人需核对轻载盖与 P1 力通道，保留 6 N 冲突，在真实载荷范围内复测三车侧推。
- [ ] 社区材料负责人按[参与核对表](docs/participation/README.md)核对根许可、模型披露和可见提交，优先准备跨领域案例。桌面原题与真机挑战分开。

1. [ ] **整室与接驳口。** 系统和场地负责人先交付柜位、站口高度、检修面、通道、真实高峰工单及工具占位表。比较[移动、固定与混合方案](docs/architecture/mobile/README.md#choose)，核算转弯、视野、交接包络和故障车撤出条件。
2. [ ] **定位与原件身份。** 视觉、控制和评估负责人先登记传感器与判据。用同一空件跑 S→W→D→S，注入错柜、重码、文字不清、失锁和停机移位。独立核验无错交、无未授权取回、无重复动作，并报告正常完成率。
3. [ ] **接收与归档。** 设备与数据负责人用[离线回执示例](docs/integration/mobile/README.md)串联仿真器发出的真实事件，核对外部写入确认与实物归还各自独立。断联后不得重复执行。复现[第六次仍未释放的边界](experiments/mobile_order/release_probe.json)，比较设备声明的最长等待时间、定期查询与重启后恢复策略。
4. [ ] **耗材与计量。** 单件交接通过后，机械与计量负责人验证整盒领用、取尖、退尖与分类清退，在[天平只参与校准的条件](docs/t03/VOLUME.md)下预登记[不同物性与硬件对照](docs/t03/MOBILE.md#study)。最后验证[模拟盲样工单](docs/architecture/mobile/README.md#experiment)。

### 哪些既有问题要带入回归？

- [ ] **对接失败回归** · 下一次冻结前，机械与策略负责人复查[工单原表第 14 行](experiments/p0/diy/orders.csv)及三次主组失败。用相同开局对比有无定位标记。基准和严格挑战组分别验收，见[通过条件](docs/status/README.md#plan)。
- [ ] **恢复后确认现场** · 控制负责人在整单仿真中注入移位、占用变化和迟到回执。交付位置、动作号、控制权和停机原因，要求零重复执行、零错误结单。
- [ ] **装配和计量复核** · 询价前核对[33 行清单](experiments/p2/v1/parts.csv)，对两处最小间距出具图纸差异记录，计量负责人另报临界质量和共用参考偏差。
- [x] **P1 与 P2 公开仿真** · [P1](experiments/p1/v1/README.md)归还 24/24，[P2](experiments/p2/v1/README.md)归还 32/32。保留异常及停机记录。

- [x] **P0 公开基准** · [初轮联调](experiments/p0/v1/README.md)与[自组方案独立验证](experiments/p0/diy/README.md)已归档。
- [ ] **自组龙门评审** · 询价前按[布置 B 和部件清单](library/assemblies/diy-v1.md)确认净空间、移动总重和 Z 轴安装方式，评审双 Y 同步异常及断电防坠。对接贴壁和释放再接触单列回归。

- [ ] **T02 对接复核** · 仿真维护者先在开发场景核对接触步长和刚度对连续到位时间的影响，提交贴壁反例。保留[原验收结果](docs/ROADMAP.md#contact)。
- [ ] **T02 学习对照** · [本地首轮七组对照](docs/status/other-studies.json)已有记录，独立评估者复核后再登记下一轮[三组仿真对照](docs/HL_COMPARISON.md#study)。固定工装、输入、预算与判据，按开局配对，分别报告最差组、违规、耗时与程序改写记录。

- [x] **T01 第五轮独立验证** · [补充 v1 复核](experiments/t01_validation/r5/README.md)覆盖 18 个新开局。原图及四种干扰各 18/18，遮挡宽度 40% 时 17/18。[一次漏发抓取指令](experiments/t01_validation/r5/occlude40-failure.gif)导致超时。后续重观测策略另开开发批次。
- [x] **DH1 仿真初筛** · [首轮](experiments/dry_handoff/v1/summary.csv) h1 视觉组 26/30，未过线。[第二轮](experiments/dry_handoff/v1/vision/summary.csv) h2 通过往返和拒绝要求。低对比压力组单列，实机未验。
- [ ] **单盒场景评审** · 机械和评估维护者按[DH1 预案](experiments/dry_handoff/v1/PROTOCOL.md#test)核查三座布局、允许观测和[独立判据](experiments/dry_handoff/v1/TASK.md#goal)。复核首程后不复位的取回、占位和错件反例，标明 S01、S13 的候选配置限制。保留 T01-dev-1 独立回归。
- [ ] **同预算学习对照** · 评估维护者按[已登记的三组预算与选择规则](experiments/dry_handoff/v1/PROTOCOL.md#dev)复核开发记录，[兼容性补测](experiments/dry_handoff/v1/CONTROLS.md)不能代替严格对照。固定规则、调参和自主编程分别冻结，未见样本按开局配对，单列错误动作和拒绝。只在结论有依据时安排[搭机评审](docs/transfer/README.md#gates)。
- [ ] **设备恢复复核** · [离线重启补记已验](experiments/p2/v1/README.md#resume)，设备维护者补交现场状态变化后的[模拟收件站](docs/integration/README.md#tests)的正常与故障回放。独立复核员应能从断联、重复回执、未解锁、错件和缺结果的日志还原最后位置、移动权与动作次数。

<a id="standards"></a>

## STD-01 如何分批统一部件与耗材？

- [x] **共用件开发版** · 2027-01-01 归档 [bench-v1 询价清单与五份 STEP](library/assemblies/bench-v1.md)和[换件复测](experiments/standard_parts/v1/README.md)。
- [ ] **跨工位复核** · [首批三项](experiments/p0/diy/README.md)已做公开仿真。机械负责人复核指根孔向和空板开度，控制负责人复核最低夹力，评估负责人保留双件超时和残留漏检反例。

- [x] **完成第一轮选型调研** · 已查[板式基准、试剂瓶与耗材实例](library/standards/README.md#specs)，把 v1、v2 冲突和三项跨系统问题整理为[19 项复核队列](library/standards/review.csv)。所有条目仍待核。
- [ ] **首台配置** · 机械与控制负责人先填写[九项装配位置](library/assemblies/dry-v0.csv)。按 S01、S13 核对行程、指尖开度、Z 轴速度和力反馈来源。未实测值保留待核，单列搭机与标定所需授权。
- [ ] **整板、瓶托与耗材** · 仓储和采购负责人在扩大载具范围前，按[比选方案](library/standards/README.md#custom)提交货号、图纸、成本和兼容表。验证有盖、换向、读码、退出、超高、反装、过载和缺货。先查现成方案，再审自制差异件。
- [ ] **库位与库存** · 仓储维护者在多工位联调前交付[单层地址表与库存事件](docs/architecture/STORAGE.md#ledger)。错码、过期、失联、满位时须保留原记录并拒绝错误派发。每个适用冲突按[关闭条件](library/standards/README.md#exit)附证据。

<a id="now"></a>

## 哪些分项课题可以并行？

- [ ] **T01 遮挡漏抓** · 策略维护者另开开发批次，在下一次冻结前比较再次观测与现有程序的漏抓、误选和超时。第五轮已公开的开局只作回归。

- [ ] **T03 整站判分** · 评估维护者在整站搜索前提交任务定义、事件表和回放测试。按[研究方案](docs/t03/README.md#s09)分别构造正确交付、错源、错杯、挂壁、在途未清、接触假重、超时和离秤后跌落的轨迹。判分端独立重算，不能直接采用策略的成功标记。
- [ ] **T03 固液工作站** · 仿真维护者在 [v4 六种预设](experiments/t03_water/v4/README.md#checks)基础上补入接收容器偏位和接触假重场景。交付可复现的操作记录和质量账本，能逐步对上来源减少量、接收增量、余料、损失和排废。新原型的演示与[纯水 v3 的验证](experiments/t03_water/v3/README.md#result)分别归档。
- [ ] **T03 计量误判** · 计量维护者在下一版程序选优前登记独立质量参照、双参考同向偏移和不规则料面测试。单列正常误拒、故障误放行和不必要的回吸。[P4.1](experiments/t03_precision/p4/README.md#results)在两台参考仪表同偏 0.3% 且工作仪表偏高 5 mg 时误放行 63/200 次，保留该失败对照。
- [ ] **空耗材取放** · 机械仿真维护者按[原核验方案](experiments/contact/v3/PLAN.md)复查空管和孔板的落座，列出步长敏感项与待标定参数。
- [ ] **T05 开合盖机构** · 机械设计维护者在[管架 v7](experiments/contact/v7/README.md)基础上检查管架定位误差、保护区、撤离后保持、回扣与寿命。保留载荷停止和关盖回弹反例。翻盖与旋盖工具分开核对换装、安装误差、受力和扭矩。

<a id="operations"></a>

## 基础动作通过后，优先准备哪些仿真？

以下是[基础操作清单](docs/OPERATIONS.md)中的首批建议。空容器测试可与 T03 并行，涉及工作台和判分的改动需独立评审。

1. [ ] **扩大工作区** · 单桌交接通过后，仿真维护者按[跨区取放](docs/OPERATIONS.md#handoff)改变工位间距与方向，增加设备入口和占用状态。重验可达、释放、稳定和退出，单列新配置结果。
2. [ ] **摇晃与搅拌** · T04 负责人先提交[空件往复和绕圈](docs/OPERATIONS.md#mix)的轨迹、滑移与掉落记录。引入虚拟物料和搅拌工具前，独立评估者定义均匀度与损失判据，保留动作完成但未混匀的反例。
3. [ ] **开合与设备交接** · 机械维护者在定点放置通过后分别加入入口、门、抽屉和锁扣。设备接口维护者用模拟回执验证未锁止、设备忙、处理中断和未允许取回的情况，逐项检查停止和恢复记录。
4. [ ] **分装与检测追踪** · T03 和 T08 负责人在单容器交付判分确定后，提交容器、孔位、工具和读数的关联记录。用总量正确但分错孔、重复分配和结果缺失的回放验收。

<a id="architecture"></a>

## 如何把固定工位与立体库接到移动工作台？

- [x] [五层、三站、三车原型](experiments/multilevel/v1/README.md)已完成正常、卡住和倾倒的运动学开发检查。已建立[暂用器材库](library/README.md)。
- [x] [三车接触开发检查](experiments/multilevel/v2/README.md)已复现收叉干涉、挡块卡滞及侧推失稳。原尺寸 15 条均失败，转盘下移仅用于诊断。
- [x] [v3 机械改版](experiments/multilevel/v3/README.md)已配对复测 63 组，原位整程通过 15/15。侧推后均落座，原规则仍记录定位面碰撞。[v2 五项冲突记录](library/review-v2.json)保留。
- [ ] **复查机械裕量。** 机械维护者按[暂用结构](library/review-v3.json)给出槽宽、滑块间隙、瓶径、载荷和重心范围。仿真维护者在下一轮复查公差、偏载和多方向侧推，分别报告最小间隙、失稳和接触载荷。
- [ ] **复核候选与安装。** 机械维护者在定型前逐项核对[待核差异](library/review-v1.json)、瓶口和托盘实测尺寸、换向扫掠与额定负载。部件和具体装配一起确认后更新版本。
- [ ] **独立验证交接。** 机械与评估维护者在下一轮交接联调前提交[托盘与工位交接约定](docs/architecture/README.md#handoff)，明确净空、支撑、操作权、通道占用和回执。用空托盘、错层、卡住、占位与回执丢失检查每一段的完成条件。
- [ ] **再比较取液方式。** 仿真维护者以五层原型为基础，对比整托送到固定头与层内抽拉取液。使用虚拟水检查高度差、振动、供水中断、废液容量和[意外倾倒](docs/architecture/README.md#recovery)。要求可追溯每件容器、未结用量和停机范围。
- [x] [方案 B 单臂工作岛 v1](experiments/multilevel/island_v1/README.md)已完成 15 对正常工单排程、90 次联锁停机与 12 次独立夹持诊断。三车 v3 接触档案保留原判据。
- [x] [单臂工作岛 v2](experiments/multilevel/island_v2/README.md)用单件底座承托，改动塔身与出口。整机接触复验 60/60，台架 12/12。旧塔、空钩和挡块反例单列。
- [ ] **单臂装配公差与故障。** 机械维护者按[复核表 B2-01 至 B2-08](library/review-island-b-v2.json)提交立杆、支撑边和塔身公差，确认夹具接口与量程。仿真维护者先复核 1.218 mm 最窄侧隙，再用原 15 单加入底座偏位、滑座误差、邻瓶自由运动、变载与升降中断。按[原交接条件](experiments/multilevel/island_v2/PROTOCOL.md#gates)保留失托与碰撞记录，另测制动和取回许可丢失。
- [ ] **保留固定布局对照。** 场地与调度维护者按[三案验证清单](docs/architecture/LAYOUT.md#verify)提交真实高峰工单、库存调用频次、入口净空和[容量表](docs/architecture/STORAGE.md#capacity)。用[工时估算](docs/architecture/layout.html#budget)初筛，再用同批空件比较固定线、单臂岛和双岛。先比较缓存和设备并行，再决定是否扩到多层。
- [ ] **最后比较并行收益。** 调度与评估维护者用同一批任务比较串行、双头并行和增加暂存位的方案。按[对照计划](docs/architecture/README.md#study)分别报告错误交付、重复动作、等待、人工介入和每小时合格交付数。

<a id="next"></a>

## 什么时候可以联调和做独立比较？

1. [ ] **整站联调。** 任务与事件定义经评审后，由仿真维护者将空器取放、身份核对、取样、分配和交付接起来。移液单按体积验收，天平只用于独立校准。按质量给料另设称量单。先用水和宽口烧杯验证，再增加其他器具和惰性颗粒。交付正常与失败回放，同一开发种子能复现。
2. [ ] **匹配预算。** 基线维护者和策略发现团队分别交付固定规则、参数优化和自主搜索程序。预先固定观测、动作、预算与排序，保留开发日志和回归记录，参考程序与发现环境隔离。
3. [ ] **冻结和评审。** 独立评估者复核代码、配置、依赖和哈希，确认开发、验证与最终评估分开保管，再按预案评估。合格率、误差、误放行、失败样本和资源消耗同时报告。
4. [ ] **后续任务。** 按[路线图](docs/ROADMAP.md#tasks)为 T04、T06、T07、T08 分别定义输入、动作、成功和失败条件。实物标定与运行另行审查和授权。

<a id="done"></a>

## 哪些成果可以直接复用？

- [x] [机械专项 v1–v7](experiments/README.md#contact)已合入主线。保留原始版本、公开回放和测试，单独列出贴壁、连续丢帧与载荷停止。

- [x] [T01 工作台](docs/t01/README.md)及[独立开发判分与进程隔离](benchmark/README.md)已实现。
- [x] [第三轮独立视觉验证](experiments/t01_validation/README.md)与[第五轮开发对比](experiments/t01_dev/2026-12-31-r5.md)已分别归档。
- [x] [固定天平上的纯水工作站 v3](experiments/t03_water/v3/README.md)已完成双路称量仿真。
- [x] [固液工作站 v4](experiments/t03_water/v4/README.md#limits)已演示六种预设的 500 mg 仿真交付，尚未验证整站接触和独立判分。
- [x] [T03-P4.1](experiments/t03_precision/p4/README.md)已完成独立分配测试。其起点为工具已装料，整站取样和搬运另验。

<a id="sources"></a>

## 依据与维护入口

- [系统路线与证据](docs/ROADMAP.md) · [迁移方案](docs/transfer/README.md) · [标准化任务书](library/standards/README.md) · [设备接入](docs/integration/README.md) · [仓储规划](docs/architecture/STORAGE.md)
- [PROJECT_SPEC.md](docs/PROJECT_SPEC.md#architecture) 规定职责。[T03 研究预案](docs/t03/README.md#s10)与[路线图](docs/ROADMAP.md)给出阶段依赖。
- [实验索引](experiments/README.md)收录主线证据。[接触专项记录](docs/ROADMAP.md#contact)列出主线已归档的版本与复核方法。
- [OPERATIONS.md](docs/OPERATIONS.md#sources) 列出设备接口、混匀和检测的调研依据。
- [AGENTS.md](AGENTS.md) 规定研究边界。[本地输出约定](results/README.md)说明如何分开保存原始记录。
