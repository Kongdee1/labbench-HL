# PCR01 v6 · 背筋通过两批空件验证，驱动和磨损仍需实测

2027-01-02。建议继续用 **H05 背面加筋**做数字样机，H04 原圆头只作对照。将导向件配选、伸入加深、轴与工装检查合并后，背筋在两批各 236 个工位及 128 组公差角点上全部符合预期，两类空件都完成了连续 24 轮开合和取还。代价是每张归档工单平均多用 0.52 秒。仍使用三条平移轴和一条联动夹爪轴。所有规格暂用，仅验证数字空件。

[三维仿真](index.html) · [同单对照](#pairs) · [移位检查](#motion) · [磨损](#wear) · [驱动响应](#drive) · [失败与重冻](#audit) · [复核](#reproduce) · [待核项](#limits) · [原始资料](#sources)

<a id="pairs"></a>
## 与 v5 相同的工单和载荷有什么变化？

每列分别跑 33 单，正常和断联重启各 3 单归档，另 27 单须按指定原因拦截。每次完整归档包括 11 件取还、66 个局部动作。公开配对全部保留了原身份、交接顺序、图像与回执，工单力值仍为 9 / 27 N。独立批重新生成起点，单列报告。

| 统计范围 | v5 背筋 | v6 背筋同单 | v6 背筋独立 | v5 圆头 | v6 圆头同单 | v6 圆头独立 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 归档 / 拦截 | 6 / 27 | 6 / 27 | 6 / 27 | 6 / 27 | 6 / 27 | 6 / 27 |
| 归档均时，s | 383.185 | 383.705 | 383.719 | 383.225 | 383.745 | 383.759 |
| 工位动作和诊断符合预期，/236 | 236 | 236 | 236 | 236 | 233 | 233 |
| 无故障工位综合通过，/182 | 182 | 182 | 182 | 52 | 79 | 79 |
| 五组载荷综合通过，/30 | 30 | 30 | 30 | 9 | 12 | 12 |
| 五组载荷最大等效应力，MPa | 319.08 | 249.72 | 250.00 | 967.76 | 814.92 | 815.60 |
| 公差角点动作完成，/128 | 120 | 128 | 128 | 120 | 96 | 96 |
| 公差角点综合通过，/128 | 120 | 128 | 128 | 0 | 0 | 0 |

数据来自 [v5 归档](../v5/validation/report.json)、[背筋同单](validation/public/back/comparison.csv)、[圆头同单](validation/public/round/comparison.csv)、[独立工单](validation/independent/back/orders.csv)和[逐项汇总](comparison.json)。236 个工位包含 182 个无故障样本和 54 个反例。五组载荷的 30 个样本已包含在 182 个样本中。角点测试对 5 项偏差取正负极值，组合为 32 种，再乘两类件与两档延迟，和工位表有重叠，不累计样本数。

**综合通过**要求取放、两次开合、退套和全部[原检查](../v5/audit.py)成功，且屈服安全系数至少 1.5、千万次疲劳安全系数至少 1.25。54 个故障反例只考核是否在规定位置按正确原因停止，不计入完成数。保护阈值沿用[原预登记](../v5/PROTOCOL.md)，夹指 3 N、凸起 30 N、座合力与单侧扣边各 35 N。停机前的子步峰值保留。

| 开 / 关等效输入，N | v5 背筋峰值，MPa | v6 背筋同单，MPa | v6 背筋独立，MPa | v6 圆头同单综合 |
| --- | ---: | ---: | ---: | ---: |
| 7 / 14 | 79.85 | 63.04 | 63.06 | 6/6 |
| 9 / 27 | 130.81 | 102.67 | 102.85 | 6/6 |
| 13 / 67 | 319.08 | 249.72 | 250.00 | 0/6 |
| 17 / 45 | 215.97 | 169.18 | 169.31 | 0/6 |
| 20 / 60 | 285.92 | 224.16 | 224.24 | 0/6 |

每行两类空件、三个起点。等效输入和凸起接触力的力臂不同。背筋配对峰值应力下降 21.7%，末端挠度从 22.66 降至 19.22 μm，接触力峰值从 28.11 增至 28.15 N。多项变化同时引入，无法单独归功于伸入量。见[配对工位](validation/public/back/probes.csv)、[独立工位](validation/independent/back/probes.csv)及[圆头反例](validation/public/round/probes.csv)。

每种截面每批还完成了 [24 项通用工装操作](validation/independent/back/witness/utility.csv)、[4 项拉拔及缺扣反例](validation/independent/back/witness/pull.csv)和 [8 项静载对照](validation/independent/back/witness/static.csv)。工装包含上夹、下夹、侧托、转座旋盖、提环、掀盖、按键与面板。倒装和原有转座按独立工装测试。

<a id="motion"></a>
## 轴到位，怎样识别工装移位？

- **配选**。只对薄壁件 D03，在原单侧半距公差内选取 +10 至 +15 μm 的件。仿真将相同归一化偏差映射到该区间。v5 的 8 组角点失抓在[背筋同单](validation/public/back/corners.csv)与[独立角点](validation/independent/back/corners.csv)中均未复现。这里假定已配选成功，尚未测量选配成本或良率。
- **伸入**。在原 X 轴啮合、接触和卸载段多走 1.5 mm，保持原速度限制。接触前用延后 2 ms、分辨率 0.02 mm 的轴读数核对 −31.50 mm 目标及测得的工装修正，允许误差沿用 ±0.35 mm。原撬空反例每批各 6 组均在接触前拦下。
- **基准**。工装有两处间距 32 mm 的被动标记。仿真只向位置检查器交付量化后的标记坐标。开动前和触碰前再次核验。基准不确定时拒绝，范围内按读数平移目标并修正偏航产生的位置偏差。末端没有新增旋转轴。此处没有对真实相机像素做定位验证。
- **额外 30 组**。每种截面均有 4 组小平移完成，16 组越界平移或偏航、4 组基准缺失或过期在预检停止，4 组途中移位和 2 组轴信号缺失在触碰前停止。途中 X 位移为 ±0.11 mm，轴读数仍可处于正常范围。见[背筋移位](validation/independent/back/shift.csv)与[圆头移位](validation/independent/round/shift.csv)。仅覆盖规定检查时点，未覆盖触碰之后突然松动。

![背筋凸起压合时的三维接触和同步读数](capture.png)

图中橙色是夹爪上的固定凸起。右侧曲线为动作中每 2 ms 的采样，报告中的峰值来自更细的积分子步。来源为本版本[同单回放](index.html)，未裁切。

<a id="wear"></a>
## 反复开合会不会再碰到后止挡？

同一件以 13 / 67 N 连续开合 24 轮后取还。v5 背筋 EP 件在第 6 轮、薄壁件在第 20 轮碰挡。v6 背筋在两批两类件上均完成 24 轮并取还。圆头的 EP 件两批均在第 4 轮压合时碰挡，薄壁件完成了动作，材料筛查仍有失败。见 [v5](../v5/validation/back/repeat.csv)、[v6 同单](validation/public/back/repeat.csv)、[v6 独立](validation/independent/back/repeat.csv)和[圆头对照](validation/independent/round/repeat.csv)。

另一次[连续 48 轮](validation/independent/back/aging.csv)在每个接触子步计算凸起所受法向力和相对切向滑移距离的乘积，按 8 轮分段累积，在卸载后更新半径、侧隙、扣边间隙及接触摩擦，保留时间、速度、姿态和驱动状态。背筋两件均完成并取还，模拟磨损深度分别为 9.83、8.98 μm。[圆头 EP 件](validation/independent/round/aging.csv)在第 5 轮碰挡，第一次几何更新尚未发生。

[预磨损](validation/independent/back/wear.csv)独立改变初始碰撞几何。背筋在 5、15、30 μm 下各 10 组综合通过。60 μm 的 10 组均被离线量规拒绝。40 μm 暂用拒绝线不代表真实极限。磨损系数、摩擦变化和侧壁退化比例均为[敏感性假设](../../../library/assemblies/pcr-v6.json)，没有将 48 轮外推到成品寿命。

<a id="drive"></a>
## 驱动究竟有多快？

模型把一阶指令滤波接在现有四轴前，保留惯量、位置增益、阻尼切换、力限幅和独立硬停止。每 2 ms 内积分 8 次，近扣合区可加密至 32 次。实现依据 [MuJoCo 位置执行器](https://mujoco.readthedocs.io/en/stable/XMLreference.html#actuator-position)的时间常数与[激活动力学](https://mujoco.readthedocs.io/en/stable/computation/index.html#stateful-actuators)。

**缺少实机响应数据**。下表为背筋空载正弦仿真，以 2 Hz 幅值增益为参考，在相邻频点间插值取首次下降至其 1/√2 处。压合阻尼下单测 Z 轴，未模拟该扫频与接触同时发生。

| 指令极点，Hz | X 轴带宽，Hz | 压合 Z 带宽，Hz | 背筋接触峰值，N | 背筋综合 | 圆头综合 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 20.36 | 6.89 | 29.41 | 10/10 | 3/10 |
| 40 | 40.35 | 7.38 | 28.13 | 10/10 | 4/10 |
| 80 | 74.67 | 7.54 | 28.13 | 10/10 | 4/10 |
| 120 | 94.93 | 7.57 | 28.12 | 10/10 | 4/10 |
| 200 | 113.50 | 7.58 | 28.12 | 10/10 | 4/10 |

数据来自[频率、增益与相位](validation/independent/back/witness/frequency.csv)、[背筋带宽挑战](validation/independent/back/drive.csv)和[圆头带宽挑战](validation/independent/round/drive.csv)。120 Hz 为暂用输入极点，Y、普通 Z 及联动夹爪对应 94.89、94.89、73.96 Hz。20 Hz 档凸起余量仅约 0.59 N。圆头共 4 组过载、1 组保持失效。原工位表中另有每批 3 个 EP 件在 13 / 67 N、延迟 2 ms 时过载，角点中各 32 组过载。

[离线响应核对程序](../../../scripts/pcr06_response.py)可读已有台架记录。CSV 列顺序为 `axis,frequency_hz,time_s,command_mm,position_mm,limited`。每轴每频点一段稳态同步采样，轴名为 `x y z jawL press` 之一。受限记录的 limited 为 1，只报告波形。脚本按幅值与相位比较五档模型，提示缺轴和限幅，不连接设备或修改冻结值。

<a id="audit"></a>
## 首次冻结为什么作废？

首次冻结 `527e4fd` 后，[两批每个截面各漏报 6 个卡轨反例](initial/validation/report.json)。依据 [MuJoCo 的碰撞过滤规则](https://mujoco.readthedocs.io/en/stable/computation/index.html#selection)，非世界父体和直接子体之间默认不生成接触。将轨道和挡块与滑动件分到同步的两个同级基座后，恢复了挡块和脊板的实际接触。未关闭全局过滤，也没有增加工作自由度。

初版的[冻结清单](initial/freeze.json)、全部逐项记录、校验和与[卡轨证据](initial/validation/public/back/probes/jam.npz)独立留档。初版其余大体积原始轨迹仅在本地 `results/pcr6/freeze0-raw` 保留。需要完整重算时，在初版提交的独立工作树复制 [start.json](initial/validation/start.json) 至该版本的 validation 目录，运行 study 的 resume 模式。首轮起点 9680998021 不进入最终成绩。

修订版从 97100 重新开发，[开发记录](development/report.json)与验证分开。两次开发各限于预登记的总预算内，局部试跑上限合计 200。修复提交 `4e5ac05`，重新冻结 `4ac543d`，策略 SHA-256 为 `cba4ac470c9a7496e9b648fed563eb254bbbce0f8600afbc05c02a1e39ec8547`。随后从不重叠的区间一次生成[独立起点](validation/start.json) 9787414039。沿用 v5 公开种子间的对应关系，独立替换工单、工位及装配偏差。两种截面同输入。确定性工装按原条件重复，不作为额外随机样本。

同一起点下，只有模型、完整积分状态、接触读数、操作和故障输入都相同的局部动作才复用已算轨迹。每张工单仍逐个推进整室时钟。不跨种子或截面复用。验证使用新生成的公开样本，未访问隐藏评估。

<a id="reproduce"></a>
## 如何复核和操作仿真？

从仓库根目录运行。Python 3.13.5、MuJoCo 3.17.0、NumPy 2.6.0 和 Pillow 13.0.0 见[运行记录](validation/report.json)。verify 逐轨检查，audit 会重新积分。前端重建使用仓库已有的 [Three.js 和 esbuild](../../t03_water/package.json)。

```sh
.venv/bin/python -m experiments.pcr.v6.study verify
.venv/bin/python -m scripts.pcr06_review --check
.venv/bin/python -m scripts.build_pcr06 --check
.venv/bin/python -m pytest -q tests/test_pcr06*.py
node experiments/pcr/v6/build.mjs
.venv/bin/python -m scripts.pcr06_live
```

打开[本机交互页面](http://127.0.0.1:8390/)后，选择批次、截面和工况。点击曲线可定位到对应的 2 ms 帧，支持逐帧、拖动旋转、局部与整室视角。整室保留每批首个起点的 11 种回放，其余两组工单保留逐项记录。自选工况只重算空件，结果不写回归档。直接打开 [index.html](index.html) 可离线使用代表性样本。

<a id="limits"></a>
## 哪些规格仍不能定型？

[38 项暂用件](../../../library/parts/pcr-v6-register.csv)包含两种互斥截面和测试工装。沿用 [v5 名义实体映射](../../../library/models/pcr-v5/mapping.csv)。[冻结原表](../../../library/parts/pcr-v6.csv)的 D06 重号，发布表仅更正标记编号。D06 保留给手柄，D08 是被动标记，J09 是离线量规。变形、公差和磨损由参数改变碰撞体。概念实体不作为加工图。

1. 控制维护者先取得现有轴同步指令、编码器和限幅记录，再比较实际相位、增益和饱和恢复，特别复核压合阻尼及最低带宽余量。
2. 机械维护者核对侧壁配选的 5 μm 窗口、磨损后间隙、扣边和背筋过渡圆角，用空件实测更新曲线。寿命、运输振动、外壳干涉、密封性仍待核。
3. 视觉维护者复核标记位置、成像可见度、读数滞后与误差分布。夹持和部分安全判断仍用仿真量，不能直接部署。未执行设备动作或生物实验。

<a id="sources"></a>
## 原始资料与程序

- [PROTOCOL.md](PROTOCOL.md) · [freeze.json](freeze.json) · [v5 同单基线](../v5/README.md) · [暂用件冲突清单](../../../library/review-pcr-v6.json)
- [model.py](model.py) · [cell.py](cell.py) · [trial.py](trial.py) · [bench.py](bench.py) · [matrix.py](matrix.py) · [run.py](run.py) · [audit.py](audit.py) · [study.py](study.py)
- [pcr06_review.py](../../../scripts/pcr06_review.py) · [pcr06_response.py](../../../scripts/pcr06_response.py) · [build_pcr06.py](../../../scripts/build_pcr06.py) · [pcr06_live.py](../../../scripts/pcr06_live.py)
