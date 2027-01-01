# 机器实验室器件库 · 核对结果与新增件

2027-01-01。本页只说两件事：现有器件库核对下来是什么状况，以及为分子生物学（QP1）和稀酸碱滴定（CH1）两条线补了哪些件。**新增件全部暂用，没有确认任何采购型号。** 机器可读的清单是 [lab-v1.json](parts/lab-v1.json)、[lab-v1-sim.json](parts/lab-v1-sim.json) 和 [instruments/lab-v1.json](instruments/lab-v1.json)，人读视图是 [lab-v1.csv](parts/lab-v1.csv)，由 `python -m scripts.library_check --csv` 生成。

[核对结果](#audit) · [改造件怎么标](#mark) · [新增件](#items) · [我做的决定](#decisions) · [仿真能用哪些](#simulation) · [还缺什么](#gaps)

<a id="audit"></a>

## 现有库核对下来是什么状况

| 项目 | 现状 |
|---|---|
| 零件目录 | [parts/v1.json](parts/v1.json) 18 项，全部 `provisional` |
| 器械目录 | [instruments/v1.json](instruments/v1.json) 18 项，全部 `provisional` |
| 工位清单 | [pcr-v4.csv](parts/pcr-v4.csv)、[pcr-v5.csv](parts/pcr-v5.csv) 各 36 行，按 `class` 分标准件、外购件、自定义件、替身、工装 |
| 跨任务清单 | [bench-v1.csv](assemblies/bench-v1.csv) 17 行，A 组询价、B 组自制、C 组待选 |
| 复核队列 | [standards/review.csv](standards/review.csv) 19 项，全部未关闭 |

核对出四个问题，都与「能不能被机器直接用」有关：

1. **没有改造件这一类。** 既有的 `class` 只有标准件、外购件、自定义件、替身、工装，`basis` 只有 catalog-envelope、legacy-mixed、concept、principle。一件买来的标准件被改过之后，库里看不出它改自哪里、改了什么、原先的哪些结论因此作废。B01 到 B08 是自制件，不是改造件，两者不能混为一谈。
2. **工位清单与目录之间没有机器可读的连接。** `pcr-v5.csv` 没有目录编号列，`bench-v1.csv` 的来源列指向仓库路径而不是条目编号。人能看懂，程序对不上。
3. **状态词各说各话。** 目录用 `provisional`，工位清单用暂用，跨任务清单用候选、待核、概念、待评审。无法统一判断「这件能不能进下一阶段」。
4. **两条线要用的件基本没有。** 载体、运动学座、可穿刺密封、穿刺针、冷区管座、供液口、单向废弃通道、pH 电极、搅拌器、注射泵、澄清判定、清洗工位，库里都没有。滴定杯现有候选 `beaker50` 装不下 75 mL 工作液量。

处置：**不改旧文件**。历史实验和冻结记录都在读它们，改了会让过去的结论失效。新增件另立 `lab-v1`，并把规则写成可校验的字段，由 [scripts/library_check.py](../scripts/library_check.py) 和 [tests/test_lab_parts.py](../tests/test_lab_parts.py) 守住。问题 2 和 3 留在旧文件里不动，新文件不再犯。

<a id="mark"></a>

## 改造件怎么标

一件 `class` 为 `改造件` 的条目，必须带 `modification`，五项缺一不可，否则校验不通过：

| 字段 | 写什么 |
|---|---|
| `base` | 改自哪个编号，必须在库里找得到 |
| `base_file` | 那个编号在哪个文件里 |
| `changed` | 具体改了什么，逐条列 |
| `reason` | 为什么非改不可 |
| `invalidates` | 这次改造让哪些既有结论或几何作废 |
| `keeps` | 哪些保持不变，可以继续引用 |

`basis` 同时要写 `modified`。反过来，非改造件带 `modification` 也算错。`invalidates` 这一项是重点：改造一件标准件，往往顺带废掉一批已经做过的仿真结论，不写出来，后面的人会拿旧结论当数。

<a id="items"></a>

## 新增了哪些件

零件 16 项（[lab-v1.json](parts/lab-v1.json)），器械 7 项（[instruments/lab-v1.json](instruments/lab-v1.json)）。其中改造件 6 项：

| 编号 | 改自 | 改了什么 | 作废了什么 |
|---|---|---|---|
| `ep15-septum` | `ep15` | 翻盖换成压入式隔膜盖 | contact v6、v7 的翻盖几何，pcr-v2 的卡盖故障复现 |
| `reagent-bottle-septum` | `gl100` | 螺盖换隔膜盖，加通气 | 陈列瓶盖外形假设 |
| `titration-cup` | `beaker50` | 50 mL 换 100 mL 高型，加定位环与导向孔 | beaker50 用于滴定的容量与外形假设 |
| `base-bottle-septum` | `gl250` | 隔膜盖，加二氧化碳吸收通气管 | 原瓶盖外形 |
| `fine-needle` | `pierce-needle` | 内径收细，末端防挂滴 | 穿刺钝头几何 |
| `sample-bottle-septum` | `c50` | 旋盖换隔膜盖 | 旋盖外形 |

两条线共用的是载体 `carrier-a`、运动学座 `carrier-seat`、机读标记位 `tag-slot`、封膜 `septum-film`、供液口 `supply-port` 和单向废弃滑槽 `waste-chute`。共用件放在 `line: shared`，这是「共享技能库」能成立的物理前提：技能面对的是同一种载体和同一种密封方式，而不是每条线各一套。

<a id="decisions"></a>

## 我替你做的决定

Ronge 去睡了，以下五项是我定的，都可以推翻，推翻的代价写在最后一列。

| 决定 | 理由 | 要改的话 |
|---|---|---|
| **称量时停搅拌**，停搅到读数稳定等 1 到 3 秒 | 边搅边称会把搅拌扰动算进质量证据。质量读数是独立证据，宁可多等两秒 | 改成边搅边称，要先实测磁场与扰动对 0.5 mg 噪声的影响 |
| **两台秤分工**：滴定杯用 `wxs`（220 g、0.1 mg），碱液瓶用 `tal221`（500 g、噪声估计 1 mg） | 满瓶碱液约 285 g，超出 wxs 量程；杯满载约 150 g，留足余量。定量精度留在杯这一侧 | 换一台大量程高分度的秤，或把碱液分小瓶 |
| **滴定杯用 100 mL 高型**（外径约 48，高约 80），不用低型 | 低型 100 mL 杯底约 50 mm，正好等于秤盘直径，坐不稳 | 换秤盘更大的秤，低型杯更好放电极 |
| **粗加用注射泵、终点前用 `zeus`** | 首次加液约 17 mL，zeus 单次 1 mL 要分十几次；终点要的是细加 | 只用一台泵，就得在量程和分辨率之间二选一 |
| **穿刺次数上限暂按 3 次设计，按 1 次使用** | 重复穿刺后的密封和残留还没验证，设计留余量，使用取保守 | 验证后按实测改 `septum.punctures_allowed` |

<a id="simulation"></a>

## 仿真现在能用哪些

每个条目都有 `simulation` 字段，三种取值：

- **`ready`（1 项）**：`plate-96-sealed`，沿用已有的 `p96` 几何，可直接在仿真里用。
- **`geometry-only`（5 项）**：`tag-slot`、`ep15-septum`、`reagent-bottle-septum`、`sample-bottle-septum`、`ep-rack`。外形有依据，但密封、穿刺、标记读取这些行为还没有模型。
- **`none`（17 项）**：只有规格和原理，没有几何，也没有接触模型。

仿真数值在 [lab-v1-sim.json](parts/lab-v1-sim.json)，43 项，每项都标了来源：7 项来自厂家资料，36 项是假设。**假设占绝大多数，所以现阶段的仿真结论只能用于排除方案，不能用于定型。** 测量量的假设给区间，判据和目标值给单点。

<a id="models"></a>

## 哪些件已经能在仿真里用？

2027-01-01 追加。载体运动学座与可穿刺封膜已有接触模型，见[共用件接触模型](../experiments/parts/v1/README.md)。建模时改正了三点座的约束点数、三点位置，并发现裸针会先弯后穿，因此新增导向套 `needle-guide`。新增微量计量泵 `micro-dose`：QP1 的模板步是 2 µL、容差 ±0.15 µL，`syringe20` 的 1 µL 分辨率做不了，改大模板体积会改掉反应体系，买分辨率比改化学便宜。

19 项未核条目在新设计下的处置见[这一份](standards/REVIEW-LAB.md)：4 项关闭、4 项只剩边界路径、5 项不属于首台范围、6 项仍要厂家资料但问题已收窄。

<a id="gaps"></a>

## 还缺什么

- 固体称量的第二台复核秤还没进仿真（化学线 E4）。
- 封膜的穿刺力、穿刺次数、残留，以及针的弯折极限，都要实做才能定。这四项一旦实测，`septum.*` 与 `needle.*` 共 8 个参数要同时换 `source`。
- 旧文件的三个问题（目录编号不互通、状态词不统一、工位清单缺编号列）没有动。要补的话，是另一单工作，且要先确认没有冻结记录依赖这些文件的字节。
- 滴定的试剂与基准物（化学线 C8）属于耗材采购，不在本库的机械范围内，只登记需求。
