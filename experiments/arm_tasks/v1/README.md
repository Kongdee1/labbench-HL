# 六轴臂 P0、P1 七项动作通过公开仿真，整单另测

2027-01-01。固定基座的 UR12e 模型在九个独立空件场景中完成了七项操作。按[预案](PROTOCOL.md)冻结后，每个场景通过 10 次公开扰动和 1 次半步长复查。另有 92 次故障按预期被拒绝或中止。**动作通过只说明在指定工位和模型中可行。** [混合工单](#orders)中，本站带标记方案完成 P0 的 18/18 单和 P1 的 9/9 单，无标记对照完成 25/27 单。实机、整线连续运行和原项目最终 benchmark 均未验收。

[后续整站联测](../../arm_station/v1/README.md#flow)将带标记的 P0、P1 工单和三杯任务顺序串联，保留空盒起抓与回位失败的首轮记录。

后续[六轴臂移液与称量](../../arm_metering/v1/README.md)已加入水、甘油转移和氯化钠给料。与本页的空盒复称分别验收。

[三维回放](index.html) · [逐项成绩](#results) · [整单](#orders) · [失败与改进](#learn) · [适用范围](#limits) · [复跑](#run) · [下一步](#next) · [来源](#sources)

![跨台仿真的三个交接座，六轴臂位于左座上方，虚线沿空盒实际轨迹越过障碍。](preview.png)

图 1　截自[标称回放](index.html)。可切换九个场景，选择检查点并跟随工件。画面显示参与碰撞检测的几何体，省略把手连接件、机壳和台面等未建模结构。橙色表示空件或操作部位。

<a id="results"></a>

## 七项操作分别做到了什么？

前两列按[预案门槛](PROTOCOL.md#gate)分项。时间是[标称运行](dev2/rows.jsonl)的仿真秒数，末列取[公开扰动复验](validation/rows.jsonl)中每项 10 次运行的最小行程或最大绝对误差，未混入故障或半步长检查。

| 分项 | 实际操作 | 标称耗时（s） | 10 次扰动中的结果 |
|---|---|---:|---|
| P0 跨台搬运 | A→B→C→B→A，相邻 800 mm，每程分别放开再夹取 | 98.845 | 40 次落座，最大偏差 0.7663 mm |
| P0 侧面装卸 | 从入口外送入，松指退出，再取回，标称水平进给 134 mm | 27.013 | 20 次落座，最大偏差 0.2808 mm |
| P0 自动换工具 | 平指、阶梯指依次对接、锁定、试提、移出、归架 | 16.532 | 最小试提 99.982 mm，两套均归架 |
| P1 抽屉和门 | 拉出抽屉再推回 | 9.789 | 最小 129.9869 mm，最大闭合残差 0.0094 mm |
| 同上 | 沿铰链圆弧开关门 | 12.717 | 最小 59.9723°，最大闭合残差 0.0489° |
| P1 旋盖和翻盖 | 受限螺纹旋开再退回 | 18.037 | 最小 120.0101°，最小升高 2.0002 mm |
| 同上 | 夹住凸耳翻开再合回 | 16.051 | 最小 99.5216°，最大闭合残差 0.5577° |
| P1 空容器翻转 | 离座、翻转、反转复位、退指 | 25.072 | 最小 179.914°，最大落座偏差 0.2051 mm |
| P1 多层架 | 从 150 mm 低位到 450 mm 高位再返回 | 29.141 | 20 次落座，最大偏差 0.2857 mm |

[复验汇总](validation/summary.json)中，90 次正常运行、9 次标称半步长和 92 次故障检查分别统计。90 次落座复核均连续稳定 0.50 s。拒绝与中止包括启动或运行中急停、设备忙、占位、数据过期、身份错误、过载、越程、夹持异常、失锁和扭矩超限。部分故障直接注入模拟信号，只能证明控制程序的响应。

<a id="orders"></a>

## 六轴臂送取后，本站能否完成整张工单？

这里按仓库的工单定义另测。六轴臂在同一 MuJoCo 场景发盒、取回，保留[空盒、关节和仿真时钟](flow/arm.py)。本站独立场景运行时暂停机械臂。每单须依次完成[规定环节](flow/PROTOCOL.md)，中止后不得续做或核销。

- P0 发出 50 g 空盒并确认回执，本站方销对接、阶梯指装卸四种空管与两种空板中的一种，解锁后原盒退库。六种型号轮流注入回执丢失、重复、乱序或延迟，另有正常回执。
- P1 发出 14,060 mg 空盒，本站模拟双通道称量、方销对接、独立驱动门屉及空管盖，扫描两次后取回。分别试原位、空座平移和两个同形空座交换标识。称量、开盖与回扣沿用 P1 分支 `1877ae6` 的[设备](../../p1/v1/device.py)、[质量](../../p1/v1/mass.py)与[控制程序](../../p1/v1/policies/adaptive.py)。本站门屉与上表机械臂直接开关面板是两种独立配置。

**建议先验证带标记方销座。** 同批 27 张正常工单中，带标记组完成 27 张，未加标记的力反馈组完成 25 张。两组使用相同开局、接触判据和运动上限，增加了位置提示并改变了探入方式。样本较少，不能据此推算实机成功率。

| 独立批次 | P0 正常整单 | P1 正常整单 | P1 异常正确停止 | P0 协议隔离 |
|---|---:|---:|---:|---:|
| [首轮，无标记](flow/validation/summary.json) | 4/6 | 3/3 | 8/8 | 28/28 |
| [修订反馈，无标记](flow/recheck/validation/summary.json) | 5/6 | 2/3 | 8/8 | 28/28 |
| [同批对照，无标记](flow/marked/validation/summary.json) | 16/18 | 9/9 | 未重复 | 未重复 |
| [同批对照，带标记](flow/marked/validation/summary.json) | **18/18** | **9/9** | **8/8** | **28/28** |

[逐单对照表](paired.csv)和[原始记录](flow/marked/validation/rows.json)显示，带标记组 54 次空盒落座最大偏差 0.6182 mm，方销均一次到位，保持时最大误差约 0.400 mm。按两组各 27 次方销尝试统计，计入未完成的耗时，带标记组平均 10.44 s，无标记组平均 17.09 s。时间仅含仿真对接段，未计相机采集和通讯。无标记组 p384 和 c15 各一单未完成，均停在对接环节。

P1 分别注入初始占位、共同比例误差、欠重、门阻挡、回扣过紧、锁止失败、退库占位和扫描变化。P0 的 28 个隔离用例包含一条正常消息链、四种可查证异常和 23 种必须拦截的异常，动作以回执代替。另测缺标、读数冲突、读数越界三例，均在发出第一条方销运动命令前停止。故障拒绝没有计入正常工单完成数。

<a id="learn"></a>

## 哪些失败改变了方案？

**机械臂动作。** [开发预案](PROTOCOL.md#budget)假设连续姿态、分段变速和夹持复核能提高完成率。在最终装配的[同批标称对照](dev2/summary.json)中，直达或固定参数基线只完成换装、抽屉、旋盖 3 项。低位跨台撞柱，侧装、翻转和货架出现掌部碰座，门把手失握，翻盖夹指撞板。将跨台工具高度从 160 调至 380 mm，调整侧向进给深度与支座位置，沿铰链圆弧分段运动后，候选程序完成 9/9 次标称和 36/36 次开发扰动。多项改动同时发生，无法分摊各自贡献。

保留[四批早期试跑](development/)、[首轮开发](dev1/rows.jsonl)和[最终开发](dev2/rows.jsonl)。早期还修正了法兰碰撞外形、指定关节的重力补偿、螺纹联动和锁定编号。每个场景留存 15 或 16 次开发运行，低于 20 次预算。复验后为回放重跑的标称轨迹与原记录逐字段一致，未计入开发或验证成绩。

**整单与对接。** 首次开发在处理退库占位时误查设备故障表，留下[15 行中断记录](flow/dev1/rows.jsonl.gz)。修正阶段判定后[第二批开发](flow/dev2/summary.json)通过。首轮复验的 c50、p96 对接未完成。[反馈修订](flow/recheck/PROTOCOL.md)对深探后的横向读数求平均，允许卸载后再修正一次。[两张旧单](flow/recheck/regression/summary.json)都完成，但第二批新样本在 ep20 与 P1 空座互换单上未完成对接。后者最深仅 0.7962 mm，在换位前已经停止。这些失败均保持未结单。

**增加定位标记。** 用不同的装配假设另行[预登记同批对照](flow/marked/PROTOCOL.md)，加装读头及标记的成本和精度待核实。环境给出三帧含外参误差、随机噪声和一次粗差的读数。复用空件架的一致性检查，控制器只得到二维定位提示和传感器反馈。未模拟原始图像。按[开发记录](flow/marked/development/summary.json)只开发一版，[四张旧单](flow/marked/regression/summary.json)回归通过，均未混入新样本。

<a id="limits"></a>

## 哪些结论还不能用于实机？

- [臂模型](rig.py)按标称连杆尺寸与简化碰撞体建模。[轨迹](path.py)求连续逆解并逐步检查关节范围与速度。六轴强制跟随，未建模真实电机跟踪、制动、线缆及完整外壳。手指有限力伺服，空件由接触带动。力、锁定和位置读数未经实物标定。
- [换装模型](run.py)在支撑、对准与身份满足时启用模拟刚性锁扣。换出的两套手指固定张开，未通电抓取。旋盖始终与座相连，不含完全取下或密封。翻盖回位角不能证明锁扣可靠。空容器用刚性空件表示。
- [扰动配置](rig.py)对适用场景改变质量比例 0.85–1.15、指面摩擦系数 0.65–1.00、初始横向位置 ±0.6 mm、机构阻力比例 0.85–1.15。九场景共用十个公开种子，不代表 90 个独立布局。各次场景之间重新初始化。两类整单均保留在本站的方销与专用工装，尚未连续执行九个动作。
- [原 P0](../../p0/v1/PROTOCOL.md)与原 P1 的环境、组数和控制输入不同。该实验需要独立评审，旧版只适用于其原装配。这里没有隐藏评估、实机运行或整项最终验收。

<a id="run"></a>

## 如何按冻结版本复跑？

在仓库根目录用 Python 3.13.5、MuJoCo 3.17.0、NumPy 2.6.0 以及[整单冻结表](flow/marked/freeze.json)所列依赖复现。命令写入新的结果目录，拒绝覆盖。运行前确认 Git 中的冻结输入无修改。

```sh
python -m experiments.arm_tasks.v1.run cross side change drawer door screw lid invert rack
python -m experiments.arm_tasks.v1.study validate results/arm-scenes-replay
python -m experiments.arm_tasks.v1.flow.study validation results/arm-order-first
python -m experiments.arm_tasks.v1.flow.recheck.study validation results/arm-order-revised
python -m experiments.arm_tasks.v1.flow.marked.study validation results/arm-order-paired
python -m pytest -q tests/test_arm_tasks.py tests/test_arm_orders.py
```

[场景冻结表](freeze.json)提交 `039e935`，策略 SHA-256 为 `cd1bd40155ba1548f3a01ca518b37bc42eb1e3bb325d5e1d3d082fc24ec09b7d`。整单依次冻结于 [9c23861](flow/freeze.json)、[a07f4e9](flow/recheck/freeze.json)、[80a133c](flow/marked/freeze.json)。逐次开局与代码版本见[场景元数据](validation/meta.json)和[配对元数据](flow/marked/validation/meta.json)。

[回放](index.html)可直接离线打开。若要重建，在独立副本中设置 `PYTHON` 指向上述环境，执行 `node experiments/arm_tasks/v1/replay/build.mjs /path/to/node_modules`，使用 Node.js 22.16.0、Three.js 0.180.0 和 esbuild 0.25.10。[生成程序](replay/record.py)先比对标称结果，再写入回放。

<a id="next"></a>

## 下一步先验什么？

1. 机械与视觉负责人先提交方销座标记位置、读头视场及误差记录。用独立标尺核查系统偏差、遮挡和三帧同向漂移，要求错误坐标不得放行。当前三帧一致性检查无法排除共同偏差。
2. 机械与控制负责人再把快换、通电夹取、开门和侧装写成一张连续空件工单。全程保留物体状态，核对换装后的工具坐标、握持、联锁与中断恢复。未确认时停止，禁止自动重发动作。
3. 评估负责人在接口和装配独立评审后，另行登记更大样本、最差工位与长时间重复运行的门槛。保持正常完成、正确拒绝和恢复失败分列。

<a id="sources"></a>

## 依据与数据入口

- [arm-v1.md](../../../library/assemblies/arm-v1.md) · [arm-v1.json](../../../library/assemblies/arm-v1.json) · [bench-v1.json](../../../library/assemblies/bench-v1.json) · [kinematics.py](../../arm_reach/v1/kinematics.py)
- [PROTOCOL.md](PROTOCOL.md) · [policy.py](policy.py) · [path.py](path.py) · [rig.py](rig.py) · [judge.py](judge.py) · [run.py](run.py) · [study.py](study.py) · [validation/rows.jsonl](validation/rows.jsonl)
- [flow/PROTOCOL.md](flow/PROTOCOL.md) · [flow/arm.py](flow/arm.py) · [flow/orders.py](flow/orders.py) · [flow/validation/rows.jsonl.gz](flow/validation/rows.jsonl.gz) · [recheck/rows.json](flow/recheck/validation/rows.json)
- [marked/PROTOCOL.md](flow/marked/PROTOCOL.md) · [marked/probe.py](flow/marked/probe.py) · [marked/study.py](flow/marked/study.py) · [marked/rows.json](flow/marked/validation/rows.json) · [export_pairs.py](report/export_pairs.py)
