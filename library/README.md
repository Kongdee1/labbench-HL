# 零件与器械库 · 暂用规格和待核冲突

**[机器实验室器件库：核对结果与新增件](MACHINE-LAB.md)** · [lab-v1 零件 16 项](parts/lab-v1.json) · [lab-v1 器械 7 项](instruments/lab-v1.json) · [43 项仿真数值及其来源](parts/lab-v1-sim.json) · [人读清单](parts/lab-v1.csv) · [改造件标注规则](MACHINE-LAB.md#mark)

截至 2026-12-31，首版收录 18 项零件与耗材、18 项器械与结构参考。**36 项均为暂用，未确认采购型号、接口或装配方案。** 这里统一编号、单位、来源和模型入口。实际采用哪一件，要和具体安装结构一起确认。

[PCR01 v5 暂用装配](assemblies/pcr-v5.json)记录 H05 背筋与 H04 圆头的材料假设、五项尺寸偏差和反馈时钟。[36 项零件](parts/pcr-v5.csv) · [碰撞体编号](models/pcr-v5/mapping.csv) · [9 个概念实体](../experiments/pcr/v5/README.md#cad) · [冲突与待核](review-pcr-v5.json)

[PCR01 v4 暂用装配](assemblies/pcr-v4.json)另列[本工位的 36 项标准件、外购件、自定义件、替身和工装](parts/pcr-v4.csv)。H04 和 H05 为互斥方案。[碰撞体编号](models/pcr-v4/mapping.csv) · [9 个概念实体](../experiments/pcr/v4/README.md#cad) · [四项冲突和三项待核](review-pcr-v4.json)

[PCR01 v3 暂用夹爪与满架](assemblies/pcr-v3.json)登记联动双指、固定凸起、两类架和留轨管套。[四项冲突和两项待核](review-pcr-v3.json) · [截面与载荷复核](../experiments/pcr/v3/README.md#rib)

[PCR01 v2 空管装配](assemblies/pcr-v2.json)单独登记窄指夹具、管体定位肩和翻盖机构。[四项冲突与两项待核](review-pcr-v2.json)说明适用范围。[单管接触检查](../experiments/pcr/v2/README.md#motion)未确认任何采购规格。

[PCR01 暂用套件](assemblies/pcr-v1.json)列出七份试剂、两种管、两档枪头和预制胶套件。[七项复核](review-pcr-v1.json)标出夹指开口、校准范围、机位复用及待验证结构。[教学实验工单](../experiments/pcr/v1/README.md#stock)

[MO4 暂用装配](assemblies/mobile-v4.json)记录三车、四个站口和双座位置。[七项冲突与待核事项](review-mobile-v4.json)包括梁高、开口、负向横移、窄间距、偏载、撤离和导向搭接。参见[整室静态极限检查](../experiments/mobile_order/v4/index.html#survey)。

自组龙门可查[四根模组和配件询价表](assemblies/diy-v1.md)、[布置 B](../experiments/p0/diy/layout.step)和[公开仿真结果](../experiments/p0/diy/README.md)。

新开发优先查 [bench-v1 共用部件和适用工位](assemblies/bench-v1.md)。[换件复测](../experiments/standard_parts/v1/README.md)保留原时限和失败记录。

[STD-01 部件与耗材统一](standards/README.md) · [19 项复核队列](standards/review.csv) · [首台装配表](assemblies/dry-v0.csv) · [使用方法](#use) · [分类](#items) · [冲突](#review) · [来源](#sources) · [五层原型](../experiments/multilevel/v1/README.md)

<a id="use"></a>

## 新任务如何复用已有部件？

1. 建模者先查[零件表](parts/v1.json)和[器械表](instruments/v1.json)，选定版本和编号，再检查[初版冲突](review-v1.json)、[接触复核](review-v2.json)、[v3 改版待核项](review-v3.json)与[处置队列](standards/review.csv)。五层原型内的“器材与冲突”可离线展开全部记录。
2. 规格来自条目的 `spec`。机械尺寸和行程默认 mm，速度 mm/s，质量 g，力 N，扭矩 N·m。体积、毫克分度等例外以字段后缀为准。旧图纸的轴序保留在来源中，安装时单独记录坐标变换。
3. 新模型优先复用[三维构件](models/v1.js)。目前可生成无盖瓶、接收杯和托盘。其余条目只保留规格、来源或原理说明。五层架和专用工位的装配关系见[模型](../experiments/multilevel/v1/model.js)。
4. 如果同名对象存在不同取值，保留原记录，按配置或版本另设编号，在冲突表中记录差异、影响和待核依据。历史实验仍读取原版本。
5. 后续确认时，由机械维护者把实际型号、图纸版本、安装接口、运动包络、负载和实测依据绑定到具体装配。复核通过后再发布新版本。产品目录中的单个尺寸不能自动确认整套装配。

<a id="items"></a>

## 零件和器械分别如何编号？

| 目录与编号 | 用途和边界 |
|---|---|
| [parts/v1.json](parts/v1.json) 的 gl100、gl250、gl500、beaker50 | 无盖瓶和接收杯。仅外形尺寸参考目录，瓶肩、壁厚、内腔、液位和陈列瓶盖暂按近似处理 |
| 同表的 ep15、ep15-open、ep20、c15、c50、p96、p384 | 接触分支的空管、孔板及 T03 的开口 EP 管。分开保存带盖与开口几何 |
| 同表的 interface78、rocker4、blade5 | 接触分支的定位板、摇臂和固定撬头。保留旧设计和新候选 |
| 同表的 rack、tray、fork、bridge | 五层架、托盘、伸叉和交接支座。项目假设 |
| [instruments/v1.json](instruments/v1.json) 的 gantry、gripper、wrist、ehmd | 接触分支的龙门、搬运夹爪、腕部传感器和转爪 |
| 同表的 xy300、zeus、wxs、thief、qc001、tal221、qh008 | T03 v4 和 V5 的运动、取料、快换、称量和专瓶候选 |
| 同表的 car、reader、dispenser、check | 五层原型的升降车、A 核验、B 取液、C 复核，均为自定义机构 |
| 同表的 inspire、linq、fluent | 厂商原理参考，未导入第三方 CAD，也未声明可直接拼装 |

记录中的 `status` 全为 `provisional`。`basis` 区分目录外形（catalog-envelope）、历史模型混合值（legacy-mixed）、项目假设（concept）和原理参考（principle）。`origin` 标识提交或厂家，`url` 指向资料，`estimate` 标识原表已区分的估计项。旧记录中的 SHA-256 来自接触分支，未重新下载核验。

<a id="review"></a>

## 哪些差异会改变设计？

[单臂工作岛 v2](../experiments/multilevel/island_v2/README.md#fit)沿用原瓶库，单件底座、双托钩、供液塔和升降驱动另存为[暂用装配](assemblies/island-b-v2.json)。[复核表 B2-01 至 B2-08](review-island-b-v2.json)记录旧塔侵入、原指形不匹配和整件超秤量程三项冲突。最小立杆侧隙约 1.218 mm，仍需扣除公差和变形。未新增确认型号。

[方案 B 单臂工作岛 v1](../experiments/multilevel/island_v1/README.md#fit)在 2027-01-01 追加[暂用装配](assemblies/island-b-v1.json)和[复核表 B01–B09](review-island-b-v1.json)。三种瓶沿用原库。新臂、夹具、双匣和接收滑座按概念件管理，未并入首版型号计数。优先核对低摩擦失抓、螺纹与夹指重叠、供液塔间隙和称量范围。

[三车 v3 参数](contact-v3.json)和[改版记录](review-v3.json)对应 S15–S19。三维回放与求解器共享[装配几何](../experiments/multilevel/v3/assembly.json)。原位取放通过 15/15，侧推时仍有内衬和侧板接触。详见[v3 报告](../experiments/multilevel/v3/README.md#fit)。原库未改，五项继续待核。

三车接触验证增加了[五项冲突和待核条件](review-v2.json)。原尺寸支脚会撞转盘。下移 8 mm 仅用于定位原因，转盘与横梁外廓的重叠反而从 2.50 mm 增至 10.50 mm。原表未变。[接触参数](contact-v2.json)中的尺寸单位为 mm，时间单位为 s，质量和摩擦均为假设。见[接触检查报告](../experiments/multilevel/v2/README.md#fit)。

首版的 11 条记录见 [review-v1.json](review-v1.json)。优先核对以下四类。

| 问题 | 影响 |
|---|---|
| 量程冲突 | 500 mL 瓶按 80% 装入模拟水约 400 g，已超过 WXS 的 220 g 量程。五层原型只计算体积，不对整瓶称重 |
| 安装冲突 | 300 × 300 mm 平面运动与 500 × 500 × 200 mm 三轴龙门需分别设计。Mini45 与 QC-001 外径均为 45 mm，孔系、载荷路径与厚度仍需核对 |
| 口径不同 | EP 管身高 38.9 mm、带盖总高 41 mm，指代不同。两版锥段 17 和 18.9 mm 的差异会影响低液位估算 |
| 候选分叉 | 侧轴摇臂与固定撬头、取粉杆与专瓶、T03 短枪头与本原型长吸头的运动路径或工具接口不同，保留各自记录 |

<a id="sources"></a>

## 来源与版本

- 称量主线的 [T03 v4 README.md](../experiments/t03_water/v4/README.md#hardware) 和 [T03 V5 README.md](../experiments/t03_water/v5/README.md#hardware) 分别按提交 `6718f16` 和 `bb6fa29` 摘录。
- [接触专项索引](../experiments/README.md#contact)收录已合并的 `labbench/grip-dock-v1` 记录。v3 参数和 v4 末端取自 `57f8bf1`，v5 固定撬头取自 `da168bc`。可在具有这些 Git 对象的仓库中只读查看原件。

```sh
git show 57f8bf1:experiments/contact/v3/parts.toml
git show 57f8bf1:experiments/contact/v3/sources.json
git show 57f8bf1:experiments/contact/v4/README.md
git show da168bc:experiments/contact/v5/README.md
```

- 新瓶型的目录尺寸来自 DWK [100 mL](https://www.dwk.com/duran-original-gl-45-laboratory-bottle-clear-without-screw-cap-and-pouring-ring-100-ml-218012409)、[250 mL](https://www.dwk.com/na/duran-original-gl-45-laboratory-bottle-clear-without-screw-cap-and-pouring-ring-250-ml-218013602)、[500 mL](https://www.dwk.com/duran-original-gl-45-laboratory-bottle-clear-without-screw-cap-and-pouring-ring-500-ml-218014401)。三家平台资料见[原型参考](../experiments/multilevel/v1/README.md#sources)。
