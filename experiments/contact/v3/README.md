# 空管和孔板取放的机械核验通过，夹持力仍需实测

2026-12-31 UTC，按六张 Eppendorf 尺寸图建立空件模型，在候选 XYZ 龙门、平行夹爪和自制支座上模拟取放。每种空件 1 个标称场景和 12 个扰动场景均完成取放。**能用于检查行程、避让和落座，尚不能确定真实夹持力或实机成功率。** 这里只做机械核验，未运行实物设备或隐藏评估。

[v4 多功能末端结构评审](../v4/README.md)采用侧钩翻盖和浮动旋盖两个换装头。[三维预览](../v4/index.html) · [六套 STEP](../v4/labbench-v4-step.zip) · [动作清单](../v4/actions.csv)

[观看六种空件同步取放](demo.mp4) · [机构](#rig) · [耗材](#parts) · [数值核验](#checks) · [实测缺口](#cal) · [复现](#run) · [来源](#sources)

<a id="rig"></a>

## 哪些真实零件可覆盖原来的动作

原版采用 [MuJoCo 滑动关节与位置伺服](../../../labbench/workcell.xml)。XYZ 有效行程 460 × 320 × 148 mm，两个独立指关节同步下发指令，开口 2–72 mm。抓取对象是直径 30–40 mm、高 44–54 mm、质量 25–50 g 的[圆柱](../../../labbench/development.toml)。[原 Z 指令速度](../../../labbench/sim.py)为 150 mm/s。对接的方销刚性安装在末端，原程序读取的是执行器力。原机构没有对应到某一台真实设备。

短边 85.48 mm 的孔板比旧夹爪最大开度宽 13.48 mm。新模型按以下候选设备的外形和能力范围设计。型号可查，转接件、控制接口、安装净空和整机兼容性仍需核实。

| 候选件及厂家资料 | 厂家参数 | 仿真实现 |
|---|---|---|
| [igus DLE-RG-0014-AC-500-500-200](https://www.igus.com/product/dle-rg-0014?artnr=DLE-RG-0014-01) | 行程 500 × 500 × 200 mm，负载上限 10 kg，重复定位 ±0.5 mm，丝杆 Z 轴最高 20 mm/s | XYZ 指令速度上限 120、120、18 mm/s。位置误差另作抽样。采用等效质量，未建立电机、皮带和丝杆传动细节 |
| [WEISS WSG 50-110](https://weiss-robotics.com/en/servo-electric/wsg-series/) | 总行程 110 mm，额定夹持力范围 5–80 N，质量 1.2 kg，外形 146 × 50 × 97 mm，摩擦抓持工件 0.8 kg | 同步约束的两个滑块。自定义阶梯指长 55 mm，每指 45 g，指垫高 7 mm、宽 16 mm。按完全闭合时内缘归零设计，孔板预开 91.5 mm |
| [ATI Mini45 SI-145-5](https://www.ati-ia.com/products/ft/ft_models.aspx?id=Mini45) | 直径 45 mm，高 15.7 mm，质量 91.7 g。三轴力范围 145、145、290 N，16 位系统力分辨率 1/16 N | 腕部安装面测三轴力和三轴力矩，扣除下游工具静重。50 Hz 采样读数另加零偏、噪声与量化。真实仿真步上的负载用于监测 |

按[参数表](parts.toml)，工具、腕部传感器、两根手指和假定 125 g 转接件合计 1.5067 kg。最大空件质量假设为 36.4 g，合计约 1.54 kg。仅完成静态质量初筛。工具从指尖至转接件顶端约 177.7 mm，实机还须确认 Z 轴安装高度、偏载力矩、走线与防撞空间。

[模型](model.py)沿用米、千克、秒和牛顿，Z 轴向上，夹指沿 X 闭合，Z 指令对应指垫下缘。XYZ 等效移动质量为 2.5、4.5、0.75 kg，名义比例增益为 32、35、45 kN/m，阻尼为 600、900、615 N·s/m，驱动限幅为 100、140、85 N。各指伺服为 3.2 kN/m 和 23 N·s/m，各自限幅 5 N。这些是设计假设。电机限幅与单点瞬态接触力不同，不能直接换算为硬件夹持力指令。

<a id="parts"></a>

## 六种耗材怎样接触手指和支座

每行链接为厂家尺寸图。尺寸用 mm，管高为闭盖约值。空件质量均为待称量的估计值。图纸及哈希见[来源清单](sources.json)。

| 型号 | 厂家尺寸与建模依据 | 估计空重 g |
|---|---|---:|
| [Safe-Lock 1.5 mL](https://www.eppendorf.com/product-media/doc/en/140027_Technical-Data/Eppendorf_Consumables_Technical-data_Safe-Lock-Tube-15-mL_Safe-Lock-15-mL-technical-drawing.pdf) | 管身直径 10.8，管体长 38.9，闭盖高约 41，底部收窄段高 18.9 | 1.0 |
| [Safe-Lock 2.0 mL](https://www.eppendorf.com/product-media/doc/en/140034_Technical-Data/Eppendorf_Consumables_Technical-data_Safe-Lock-Tube-20-mL_Safe-Lock-20-mL-technical-drawing.pdf) | 直径 10.8，管体长 40，闭盖高约 42，圆底段高 7.7 | 1.2 |
| [Conical 15 mL](https://www.eppendorf.com/product-media/doc/en/2076715/Consumables_Technical-data_Conical-Tube-SafeCode-15-mL-screw-cap_Conical-Tube-SafeCode-15-mL-screw-cap-Technical-Drawing.pdf) | 直径 17.15，闭盖高约 121，盖径 22.3，锥底高 21.72 | 6.5 |
| [Conical 50 mL](https://www.eppendorf.com/product-media/doc/en/2076730/Consumables_Technical-data_Conical-Tube-SafeCode-50-mL-screw-cap_Conical-Tube-SafeCode-50-mL-screw-cap-Technical-Drawing.pdf) | 直径 29.8，闭盖高约 116，盖径 34.7，锥底高 15.2 | 12.5 |
| [Microplate 96 V PP](https://www.eppendorf.com/product-media/doc/en/127681_Technical-Data/Eppendorf_Consumables_Technical-data_Microplate-96-V-Microplate-96-V-Technical-Drawing.pdf) | 127.76 × 85.48 × 14.35，8 × 12 圆孔，孔距 9，开口直径 7 | 23 |
| [Microplate 384 V PP / SafeCode](https://www.eppendorf.com/product-media/doc/en/127693_Technical-Data/Eppendorf_Consumables_Technical-data_Microplate-384-V-Microplate-384-V-Technical-Drawing.pdf#page=2) | 127.76 × 85.48 × 14.35，16 × 24 方孔，孔距 4.5，开口边长 3.8 | 28 |

[384 孔板图纸第一页](https://www.eppendorf.com/product-media/doc/en/127693_Technical-Data/Eppendorf_Consumables_Technical-data_Microplate-384-V-Microplate-384-V-Technical-Drawing.pdf#page=1)把总长标为 124.76 mm，第二页标为 127.76 mm。暂按第二页 SafeCode 外形，采购前须复测。两种板均按图纸截面把上部简化为 81.5 × 123.4 mm，裙边高暂取 5 mm。孔位用于显示，内部孔腔不参与碰撞，只验证板外侧搬运和板座对接。

管底使用分段旋转轮廓生成的凸网格，盖和 EP 翻盖凸耳参与碰撞。管盖保持闭合，凸耳朝 Y 轴，不含随机盖朝向。锥底端径和圆底弧线为近似。支座是自定义单孔定位座，底部承托，顶部导向，名义单边间隙 0.85 mm。板座以底面和八个限位块定位，名义单边间隙 1.1 mm。未验证密排管架上的相邻管干涉、管壁变形、透明件视觉或装液后的动态响应。

<a id="checks"></a>

## 哪些结果能复现，哪些对步长敏感

[动作程序](motion.py)只使用标称型号和工位，物体为自由刚体，全程靠接触移动。先在源位提起 56 mm，保持后水平移动 190 mm，再下放、松开并撤离。按[预案](PLAN.md)分别检查抓稳和落座。没有在线视觉寻位、主动纠偏或探索策略。这是公开机械开发检查，原 [v2 评分](../v2/README.md)不适用于 v3。

先做了[第一轮](setup1.jsonl)和[第二轮](setup2.jsonl)标称调试，每种用 2/16 条预算。初版 1.5 mL 管夹紧开度只有 10.121 mm，收紧指垫接触求解后为 10.765 mm。两版记录分别对应提交 `9a41236` 和 `b2aea45`，种子 0，步长 1 ms。未据此校准真实材料。

冻结后的[首轮清单](sensitivity/manifest.json)记录了全部输入、依赖及随机源，提交 `b205dc2`，动作程序 SHA-256 前缀 `31fada50b8`，根种子 52176。每种空件的 12 组扰动共用相同随机源。每次固定轴偏差各 ±0.5 mm，目标座平移各 ±0.4 mm、偏航 ±0.45°、俯仰与横滚各 ±0.25°。此外改变管径 ±0.08 mm 或板长宽 ±0.20 mm、导向间隙 ±0.20 mm、空重 ±30%、轴比例增益 ±20%、指垫摩擦系数 0.35–1.10、目标座摩擦系数 0.20–0.55。区间内均匀抽样。轴固定偏差是对重复定位指标的简化压力测试。传感器另加每轴 ±0.05 N 零偏、标准差 0.04 N 的独立高斯噪声，未用于动作纠偏。

| 0.25 ms 事后复核 | 标称取放 | 扰动抓稳 | 扰动落座 | 落座最大单轴误差 mm | 去皮后腕部 Z 峰值 N |
|---|---:|---:|---:|---:|---:|
| EP 1.5 mL | 1/1 | 12/12 | 12/12 | 0.498 | 2.298 |
| EP 2.0 mL | 1/1 | 12/12 | 12/12 | 0.138 | 3.725 |
| 15 mL | 1/1 | 12/12 | 12/12 | 0.196 | 0.991 |
| 50 mL | 1/1 | 12/12 | 12/12 | 0.268 | 0.806 |
| 96 孔板 | 1/1 | 12/12 | 12/12 | 0.574 | 0.676 |
| 384 孔板 | 1/1 | 12/12 | 12/12 | 0.581 | 0.597 |

位置指物体底部参考点相对目标座局部中心。两列最大值包含标称样本。全部 78 个场景在[预定双步长](sensitivity/rows.jsonl)和[事后 0.25 ms 复核](quarter/rows.jsonl)中均完成，合计 234 条数值轨迹。每条标称轨迹约 13.24 s。重复计算不增加样本数。[视频](demo.mp4)回放 1 ms 标称场景，每个画面使用独立相机比例，指标与原始记录逐一核对。

**数值异常仍需保留。** 1 ms 时，1.5 mL 管场景 1947679826 在 11.466 s 报告了 5.001 mm 的指管重叠，按同一时刻真实几何计算，X 向投影重叠仅 0.0011 mm，见[异常复核](contact_check.json)。此处的接触深度不可信。全组最大指管或指板重叠在 0.5 和 0.25 ms 下分别为 0.173 和 0.080 mm。两个细步长之间，最终单轴误差变化最多 0.045 mm，但单接触点峰值力变化可达 2.473 N，见[分项比较](compare.csv)。后续机械检查使用 0.25 ms 并对照 0.5 ms。新增的 0.20 mm 重叠警告仅供排查，未更改任何原始成绩。

<a id="cal"></a>

## 还差哪些数据才能判断实机一致性

[实测记录表](measurements.csv)的实测值、仪器、批号和原始记录均留空。建议按以下顺序补齐。

1. 机械负责人先核实具体采购型号、转接孔位、工具坐标和支座实物。优先测 1.5 mL 管闭盖外形、空重、盖朝向与支座配合，以及 384 孔板总长和实际夹持面高度。
2. 在获得实物测试授权后，用空件记录夹爪开度与法向力、夹垫摩擦、管壁压缩与恢复、轴跟随误差和传感器偏置与延迟。保留原始曲线和测量不确定度。夹持力上限应依据实测损伤边界和硬件安全审查设定。
3. 在新版本中拟合参数，用另一个批次盲测滑移、落座误差、接触力和节拍。试验前固定容许偏差、失败定义和样本量。通过独立审核后再决定是否迁移策略。禁止用当前仿真通过数代替实机验证。

<a id="run"></a>

## 如何重放和复核

按[仓库环境](../../../README.md#start)安装。以下命令只运行仿真或读取存档。批量复跑需干净工作树和新输出目录。

```sh
.venv/bin/python -m experiments.contact.v3.check ep15 --seed 1947679826
.venv/bin/python -m experiments.contact.v3.compare
.venv/bin/python -m experiments.contact.v3.contact_check
.venv/bin/python -m experiments.contact.v3.run results/dry-paired
.venv/bin/python -m experiments.contact.v3.refine results/dry-quarter
.venv/bin/python -m pytest tests/test_contact_v3.py -q
```

<a id="sources"></a>

## 来源与复核文件

[厂家原始链接与 PDF 哈希](sources.json) · [parts.toml](parts.toml) · [核验预案](PLAN.md) · [工装](model.py) · [裁判与记录](bench.py) · [冻结清单](freeze.json) · [细步长清单](quarter/manifest.json) · [步长比较](compare.csv) · [回归测试](../../../tests/test_contact_v3.py) · [旧版机构](../../../labbench/workcell.xml)
