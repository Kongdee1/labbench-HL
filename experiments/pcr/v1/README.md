# PCR01 四管教学实验仿真 · 从冷冻领料到五泳道判读

2027-01-01。把 [miniPCR bio 的四管教学实验][manual]放入 MO4 整室场景，验证同一管样品能否从领料一直追溯到胶图。冻结后 33 次仿真中，正常与断联恢复共 6 次归档，9 类异常共 27 次在预定位置停止，未发现错单归档。[逐次结果](validation/summary.csv)

[打开交互场景](index.html) · [科学问题](#question) · [试剂和容器](#stock) · [动作分解](#actions) · [读胶证据](#read) · [结果和异常](#results) · [暂用规格](#limits) · [复查方法](#run) · [来源](#sources)

![成像位的前排为五个泳道，后排为标记和四支反应管。屏幕显示当前工单的模拟胶图](g304.png)

图 1　起点 5293960379 的[正常工单回放](index.html)，截取 218.67 仿真秒时的 G304 三维视口。上方屏幕显示[本次模拟胶图](validation/gel-5293960379-normal.png)，前排绿色示意条表示泳道已上样。

<a id="question"></a>

## 真实教学实验要回答什么？

原型为 miniPCR bio **Cystic Fibrosis Lab: Missy Baker Missing™**，套件 KT-1000-03，教师手册 v2.3。问题是两份待判模板 A、B 各自的条带更接近哪份长度对照。课堂实验用预制模板模拟人类样品，将片段长度差放大到约 300 个碱基对，方便观察。[手册第 36 页][design]

因此，机器人取的是**已标记的模板原管**。工单没有采样、提取 DNA 或从胶中回收目标片段。H 和 D 是长、短片段对照，均预期有带。本套四管设计没有无模板对照，不能据此排除污染。也不能用这些结果判断人的身份或健康状况。

本轮所有容器和试剂均为数字替身。研究假设是三车交接能保持原管、分装管、反应管、泳道和档案一一对应，并在证据不足时停止。载盒使用连续接触仿真。管内转移检查体积账，设备内部按事件演练。**没有真实扩增、上机或生化测量。**

<a id="stock"></a>

## 场景里放了哪些试剂和容器？

按[手册第 5–8 页][stocks]将整盒库存和单组领用分开。原厂对这套试剂给出的收货后存储期为冷冻 12 个月、冷藏 1 个月。场景选冷冻库存方案，另在扩增后区为标记 L 设置独立仓。仓位划分、编号和余量核算由本项目定义。

| 数字试剂 | 工位 | 整盒库存 µL | 本组分装 µL | 完成后 EP 余量 µL | 身份和去向 |
|---|---|---:|---:|---:|---|
| MM，2× EZ PCR Master Mix（Load Ready） | F101 | 700 | 75 | 15 | 四支反应管的共用预混液 |
| PM，3× Primer Mix | F101 | 500 | 50 | 10 | 四支反应管的引物混合液 |
| A、B，两份待判模板 | F101 | 各 100 | 各 10 | 各 5 | 分别对应 P1、P2 |
| H、D，两份长度对照 | F101 | 各 100 | 各 10 | 各 5 | 分别对应 P3、P4 |
| L，Fast DNA Ladder 2 | G304 | 150 | 15 | 5 | 仅进入标记泳道 G1 |

[暂用装配表](../../../library/assemblies/pcr-v1.json)按一组配 **7 支 1.5 mL EP 分装管、4 支 0.2 mL 薄壁 PCR 管、1 份预制胶套件**。前六支 EP 的位置随起点改变，EP7 固定在后区。EP 管与薄壁反应管分别领用和记账，即使对应相同模板也有独立管号。另设两档模拟移液头、枪头位和退头记录。胶套件包括 2% 琼脂糖预制胶、荧光染料与 TBE 缓冲液，读取端代表蓝光成像设备。[手册第 6–11 页][supply]

正常单共记 **24 笔体积转移**，分装 7 笔、配液 12 笔、五泳道上样 5 笔。按每笔使用一支新枪头预算，小量程 22 支、大量程 2 支。这是仿真核销规则。配液后四管各记 30 µL，读胶取用后各余 20 µL。[逐笔记录](validation/transfers.csv)可查起点、情形、原管、目标管、体积和枪头编号。量取单位始终为 µL，天平只属于另行校准环节。

<a id="actions"></a>

## 三台车和四个工位怎样分工？

[动作表](actions.csv)将 48 个事件名分成 18 组，关联[工作能力表](../../../docs/capabilities/actions.csv)的 49 个编号。映射表示这项能力在何处被使用或需要补测。每组均注明证据和缺口，不能把编号数当作实物验收数。

| 位置与责任 | 工单做什么 | 通过条件 |
|---|---|---|
| F101 冷冻与分装 | 核批次和存储记录，开仓，按身份领出 MM、PM、A、B、H、D，领空管，逐笔分装和复盖 | 每个原管对应一个 EP，余量可追溯。原管归位与 EP 残余隔离分开记录 |
| G304 标记仓 | 单独领出 L 和 EP7。M03 将标记盒放在车上侧座 | 标记不经过洁净配液台 |
| 三车并行取盒 | M01 取分装盒，M02 取空反应管架，M03 取标记盒。停靠后用模拟腕部相机的 RGB 图读载盒号，再夹持、抬升、落座、退指 | 载盒、站口、抓放次序和接触证据均匹配 |
| W202 洁净配液 | M01 送分装盒到台面。M02 携反应管架停靠。固定工位核管位、开盖、取头、吸排、退头、锁盖、混匀和集液 | 四管的组分、体积和封盖状态全部符合本组清单，才移交设备 |
| F101 与 T303 并行 | M01 把 EP 余量送回隔离位，M02 把反应管架送到热循环位 | 载盒有支撑，核对组成摘要，设备只登记一次启动 |
| T303 热循环 | 模拟设备占用与完成信号，断联后查回原运行号 | 完成和放行分开确认。未经放行，M03 不得伸臂取回 |
| G304 电泳和成像 | M03 将已放行的管架送入后区。逐个核对 G1–G5 的 L、A、B、H、D，记录胶图和判读 | 任一来源错位即停。标记峰、对照与样品都要能判读 |
| 后区与档案 | M03 取回余管并停回指定停车位，后区归属保留。核对原始像素摘要与结果回执 | 工单号、运行号、图像、判读、泳道和移液记录共同绑定。错回执不能结单 |

原始教学操作见[手册第 17–19 页][procedure]。三车分工、设备互锁、检查时点与故障处理来自本项目的[预登记](PROTOCOL.md)、[工单程序](trial.py)与[独立检查](audit.py)。本轮固定流程使用公开教学设计，未做新策略搜索。

<a id="read"></a>

## 模拟图和手册照片各自说明什么？

[读胶页面](index.html#read)左侧为当前工单生成的模拟图，右侧为公开照片的五条亮度曲线。长度单位 bp 表示碱基对。下表保留插值计算值的一位小数，精度受图像分辨率和标记点限制。

| 输入 | A（bp） | B（bp） | H（bp） | D（bp） | 对照判读 |
|---|---:|---:|---:|---:|---|
| [手册第 34 页照片][photo]的[数值提取](guide34.csv) | 722.7 | 398.4 | 708.8 | 398.4 | A 接近 H，B 接近 D |
| [起点 5293960379 的模拟图](validation/gel-5293960379-normal.png) | 700.2 | 401.0 | 692.4 | 405.7 | A 接近 H，B 接近 D |
| [同一起点缺长对照](validation/gel-5293960379-weak_control.png) | — | — | 缺带 | — | 拒绝出结果 |

手册照片只作单独复核。用 115 dpi 渲染第 34 页，对第 348–410 像素行，从每条泳道中间取 46 像素宽的绿色与蓝色之差的中位数。只分析能分辨 766、500、300 bp 三个标记的位置窗口。[提取程序](../../../scripts/pcr01_reference.py)核对原 PDF 摘要，没有读取图片下方的答案表。

[判读器](optics.py)只接收强度曲线。以三个标记峰在对数长度上局部插值，检查两份对照各有单峰且在标称长度 ±10% 内，样品必须唯一匹配一份对照。±10% 是本项目预登记判据。模拟图的长短类别已预设，扰动包括位置、亮度和噪声。[回归测试](../../../tests/test_pcr01.py)交换 A、B 输入时判读也随之交换。手册照片是已知示例，未作为独立盲样或真实实验室测量。

<a id="results"></a>

## 33 次验证中哪些完成，哪些停机？

[开发组](development/report.json)使用起点 91700，共 11 次，2 次归档、9 次拦截。冻结前的初次联调曾把模板身份当成容器唯一标识，导致无法同时发放同模板的 EP 管和反应管。已改为容器号唯一，模板身份单独绑定，补入回归测试。

[冻结](freeze.json)后使用[新起点](validation/start.json) 5293960379–5293960381。每个起点跑同样 11 种情形，改变车辆出发时刻、分装管排列和模拟图光学参数。每次上限 200,000 步，步长 2 ms。[验证摘要](validation/report.json)记录 2,417,482 步、201 次载盒抓放、123 次腕部核验，车间包络最小间距 460 mm，独立核验失败 0 次。

| 情形 | 次数 | 观察结果 |
|---|---:|---|
| 正常 | 3 | 全部归档，平均 239.435 仿真秒 |
| 启动后断联恢复 | 3 | 全部查回原运行号，平均 240.655 仿真秒。配对增量 1.220 秒，无重复启动 |
| 冷链缺证、取错原管 | 各 3 | 在领料阶段停止 |
| 缺枪头、错反应管、未锁盖 | 各 3 | 拒绝继续，热循环仪均未启动 |
| 仪器未放行 | 3 | 保留锁定和在位管架，未进入后续成像 |
| 泳道错配 | 3 | 第二泳道核对时即停，未生成图像 |
| 长对照缺带 | 3 | 保留原图，拒绝给出样品判读 |
| 归档回执错单 | 3 | 保留原图和判读，拒绝结单 |

[逐次结果](validation/summary.csv)和[原始事件](validation/trials.jsonl.gz)分列完成与拦截。三个起点中，正常单与对应恢复单的运行号、体积账、图像摘要、判读及回执均一致。仿真压缩了仪器等待，时长不能换算为实际 PCR 耗时。断联恢复只检查逻辑连接中断，不覆盖掉电丢失运行记录。三起点配对结果不能外推真实成功率。

<a id="limits"></a>

## 哪些规格还不能定型？

[七项冲突及待核记录](../../../library/review-pcr-v1.json)延续[MO4 约束](../../../library/review-mobile-v4.json)。两个读数位分别用作热循环和成像，没有可相互替代的备用位。三车按空载盒仿真。冷柜门、放大管架、单管、移液头和热盖在页面上按事件显示，未参与整机接触求解。原管和单管标签尚无相机图像核验。冷链、混匀、热循环、废弃物去向和分区隔离尚无物理测量。

下一轮由机构负责人用空管验证管架、盖耳、夹指与热盖之间的间隙。现有双指名义最小开口 38 mm，暂用 EP 管直径只有 10.8 mm。计量负责人应另做小体积独立校准，不能沿用 [C3 的 150–420 µL 四档结果](../../capabilities/v3/README.md#volume)。这两项未确认前，保留固定载盒和数字体积账。

<a id="run"></a>

## 怎样回放和复算？

在仓库根目录按[初始化说明](../../../README.md#start)准备环境。已打包的 [index.html](index.html)可回放第一个验证起点的 11 种情形。点击“从头”再播放，或点击“冷冻柜”“三车取盒”“配液”“读胶”跳到对应时刻。点击动作行或照片可查看交接。用本机服务可以输入新起点重新仿真，结果只留在页面中。

```bash
.venv/bin/python -m scripts.pcr01_live
# http://127.0.0.1:8385/
```

复核时使用 Python 3.13.5、NumPy 2.6.0、MuJoCo 3.17.0、Pillow 13.0.0。开发代码 debb9b1，冻结提交 c0b1366，验证归档 6237f69。流程与检查代码的 SHA-256 为 `2d3a138c34368d7b7b16d2f754166b0a60618882113988e9ab947fe2c3ffc64e`。下列命令分别核对摘要、复跑开发和验证、复核页面数据、运行回归，以及从自行保存的原版手册复核照片数值。最后一项使用 Poppler 26.11.0。

```bash
.venv/bin/python -m experiments.pcr.v1.study verify
.venv/bin/python -m experiments.pcr.v1.study audit
.venv/bin/python -m scripts.build_pcr01 --check
.venv/bin/python -m pytest -q tests/test_pcr01.py tests/test_pcr01_records.py
.venv/bin/python -m scripts.pcr01_reference /path/to/manual.pdf --check
```

本轮已复跑 11 次开发和 33 次验证，归档文件一致。重建前端使用 Node 22.16.0，以及 [t03_water](../../t03_water/package.json) 的 Three.js 0.180.0 和 esbuild 0.25.10。安装依赖后运行 `node experiments/pcr/v1/build.mjs`。仅本机服务支持重算，没有设备控制接口。

<a id="sources"></a>

## 来源与原始文件

- [KT100003_miniPCR_MissyBaker_InstructorGuide_V2.3_110525.pdf][manual]，miniPCR bio，2025 年 10 月版，第 5–11、17–19、34、36 页。原始示例图归出版方，仓库仅保留数值曲线和提取方法。
- [pcr-v1.json](../../../library/assemblies/pcr-v1.json) · [actions.csv](actions.csv) · [ledger.py](ledger.py) · [trial.py](trial.py) · [audit.py](audit.py) · [optics.py](optics.py) · [study.py](study.py)
- [MO4 接触模型](../../mobile_order/v4/README.md) · [预登记](PROTOCOL.md) · [冻结记录](freeze.json) · [验证摘要](validation/report.json) · [逐笔体积账](validation/transfers.csv) · [复核测试](../../../tests/test_pcr01_records.py)

[manual]: https://www.minipcr.com/wp-content/uploads/KT100003_miniPCR_MissyBaker_InstructorGuide_V2.3_110525.pdf
[stocks]: https://www.minipcr.com/wp-content/uploads/KT100003_miniPCR_MissyBaker_InstructorGuide_V2.3_110525.pdf#page=5
[supply]: https://www.minipcr.com/wp-content/uploads/KT100003_miniPCR_MissyBaker_InstructorGuide_V2.3_110525.pdf#page=6
[procedure]: https://www.minipcr.com/wp-content/uploads/KT100003_miniPCR_MissyBaker_InstructorGuide_V2.3_110525.pdf#page=17
[photo]: https://www.minipcr.com/wp-content/uploads/KT100003_miniPCR_MissyBaker_InstructorGuide_V2.3_110525.pdf#page=34
[design]: https://www.minipcr.com/wp-content/uploads/KT100003_miniPCR_MissyBaker_InstructorGuide_V2.3_110525.pdf#page=36
