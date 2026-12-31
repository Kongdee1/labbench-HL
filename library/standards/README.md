# STD-01 部件与耗材统一任务书

先统一**机器人接触的位置、设备接收的外形和库存中的身份**。板、架和槽优先比较已有板式外形。高瓶用独立瓶托。移液头和枪头按已验证的组合管理。优先买现成件，差异集中在可替换的托座或内衬。暂不自制全套耗材。

2026-12-31 选型调研。器材库 v1 的 [18 项零件](../parts/v1.json)和 [18 项器械](../instruments/v1.json)均为暂用。已建[复核队列 review.csv](review.csv)，v1 的 11 项、三项跨系统问题和 v2 的五项，共 19 项均未关闭。候选示例供比选，未下单、未实测。

2027-01-01 补充 [bench-v1 询价清单与概念图](../assemblies/bench-v1.md)和[跨任务开发复测](../../experiments/standard_parts/v1/README.md)。19 项复核仍待关闭。

[先解决什么](#queue) · [公开规格](#specs) · [耗材候选](#options) · [何时自制](#custom) · [怎样交付](#exit) · [资料](#sources)

<a id="queue"></a>

## 什么差异会挡住下一阶段？

| 决策点 | 复核编号 | 当前处置 |
|---|---|---|
| 第一台干式样机 | S01、S13 | 优先确认龙门、指垫、反馈与控制器。[首台装配表](../assemblies/dry-v0.csv)按实际组合填。同名速度先分清是指令变化率还是轴速 |
| 从小盒扩大到整板 | S12 | 主线 72 mm 开度比板底座短边少 13.48 mm。候选夹爪 110 mm 是总行程，仍需核指垫净开度与落座后可退出空间 |
| 设备或工具接入 | S03、S04、S08–S11 | 先审安装孔系、工具占用空间、负载路径、量程。同为 45 mm 外径的腕部传感器和快换器不能据此叠装。500 mL 瓶装 400 mL 模拟水，仅水已超过 220 g 固定秤量程 |
| 库位与多层布局 | S02、S05–S07、S14–S19 | 分开管身高和闭盖高。核对瓶托、伸叉、导向与交接面，厂商布局只用作参考。[v2 原尺寸整程 0/15](../../experiments/multilevel/v2/README.md#results)，下移转盘只作诊断。[v3 复测](../../experiments/multilevel/v3/README.md#fit)原位整程 15/15，公差和载荷待核 |

[review.csv](review.csv) 的 S01–S11 与 [review-v1.json](../review-v1.json) 逐项对应。S15–S19 对应 [review-v2.json](../review-v2.json)。来源列从仓库根目录解析。负责角色、处置和关闭证据逐行登记，未核项只阻断依赖它的组合。器材库新版本要单独核查增量，不能沿用旧结论。

<a id="specs"></a>

## 可直接引用哪些规格，哪些还要自己定？

| 对象 | 外部依据和版本 | 项目采用范围 |
|---|---|---|
| 板式底面 | [SLAS 1-2004 (R2012) §4.1][foot] 标称长 127.76 mm、宽 85.48 mm。距外角 12.7 mm 内 ±0.25 mm，沿边任意点 ±0.50 mm | 用于筛选底座和设计量规。公差是外形约束，夹具间隙还要计入装配、定位误差与变形 |
| 高度、裙边和孔位 | [SLAS 2][height]、[3][flange]分别给高度、底部外缘，[4 和 6][slas]分别涉及孔位和孔底高度 | 查明每个货号适用的条款。v1 的裙边高 5 mm 是估值。上盖、码区、内衬、抓取面与堆叠另查 |
| 玻璃螺口瓶 | [ISO 4796-1:2016][iso-bottle] 覆盖螺口瓶，[DIN 168-1][din] 涉及玻璃容器圆螺纹。[DWK 对 GL 45 的说明][thread]指向玻璃螺纹外径 | 同口型可缩小盖件候选范围。盖外形、内衬、锁紧状态、瓶肩和含盖总高按组合货号确认 |
| 自动移液系统 | [ISO 23783-1:2022][iso-liquid] 和 [第 3 部分][iso-report] 涉及整机的一般要求及体积性能报告，包括枪头等必要部件 | 作为后续系统验收依据。标准目录未给出跨品牌枪头互换承诺，质量仿真成绩也不能充当体积校准 |
| 身份与设备 | [GS1 标识字段][gs1]、[SiLA 2][sila]、[OPC UA LADS][lads] | 复用上游标识，另设单件号和位置号。设备按实际支持的协议适配，分别验机械交接、回执和联锁 |

**版本限制。** [ANSI 2023-10-06 撤销公告，第 46–47 页][withdraw]列出 ANSI/SLAS 1、2、3、4-2004 (R2012)，原因是超过规定期限未修订或复审。[SLAS 目录][slas]仍提供相关图纸。这里引用历史几何基准，采购要求写明具体图号、版本和实测项目，不宣称现行 ANSI 认证。该公告不能说明第 6 号的状态。ISO 和 DIN 只按公开范围选型，合规审查另核全文及适用地区。

<a id="options"></a>

## 什么适合现成采购，什么适合用托座适配？

| 类别与代表候选 | 能省掉的动作 | 限制和优先检查 |
|---|---|---|
| **带标识的空架** · [Micronic 96-1][rack] 有侧面一维码与底部二维码 | 按整架收发，在固定方向读架号，减少逐件搬移 | 先要底码视线、盖锁和防反装检查。架号不能替代每一件的身份，也不假定兼容现有 EP 管 |
| **孔板** · [器材库 p96、p384](../parts/v1.json) | 共用板座，换板型时更换孔位描述 | 整板验证先从 p96 空板开始。p384 [图纸页间总长差异](../../docs/ROADMAP.md#contact)待核。两种板分别看裙边、挠曲、上盖、方向标记 |
| **板式储液槽** · [INTEGRA Automation Friendly][reservoir] 有底座和可换内件、分栏规格 | 工位复用底座，减少重新找正 | 仅作工位候选。核对组合高度、支撑、识别、材料和用途。开口槽不能直接替代储存包装 |
| **螺口瓶与瓶托** · DURAN Original GL 45，100、250、500 mL | 统一口型候选。托底搬运可减少夹爪直接接触不同外径曲面的需要 | 首选保留原包装。分规格内衬防转、限位。单列瓶体、盖和托号。不得仅凭外形批准分装、换盖或长期储存 |
| **枪头、盒、适配器** · [Opentrons OT-2 与 Flex][tips] 是两套不可互换的例子 | 成套补给，整盒追踪余量和使用状态 | 先定头型，再锁枪头、盒、底座和固件清单。外形相近也要查[夹具定义][grip]。这些例子没有证明与库内 zeus 兼容 |

**为什么瓶托单列？** 同为 500 mL GL 45 的 [218014401 无盖瓶][bare]和[218014459 含盖环组合][cap]，外径均为 86 mm，高度分别为 176、181 mm。只看瓶身已比板式标称宽度多 0.52 mm。若禁止外伸，瓶身本身就放不进板宽，更没有内衬余量。[五层原型](../../experiments/multilevel/v1/README.md#route)的 150 × 150 mm 方托只作运输候选。可比较双规格托座和共用外部交接面的转接托盘，不把方托标为标准板。

<a id="custom"></a>

## 什么时候值得自制接口？

1. 采购与机械负责人对同一任务比较原装套件、标准载具加内衬、自制件三种方案。逐项记录来源、货号、供应周期、最小包装、价格日期和替代供应商。没有报价就留待核。
2. 先排除抓不到、放不下、看不清编号、量程不足、厂商不支持或储存条件不明的组合。其余用相同任务序列比较错放、每次交付换装数、人工补给次数、合格件/小时、耗材成本/合格件和占用格数。
3. 只有现成组合缺少共同定位面、支撑或防错结构，且适配件无法解决时，再提自制方案。写清缺口、图纸、公差、量规、维护和退回原装件的方式。优先自制可逆的外部适配件。与内容物接触的材料和密封用途须独立审查。

<a id="exit"></a>

## 谁负责关闭任务？

- **装配冻结前**，机械和控制负责人交付首台清单、接口坐标图和单位表。把每项判为适用、限特定组合、排除或待核，附证据、复核人和日期。未核值不得进入已确认配置。
- **扩展到整盒和瓶托前**，仓储与机械负责人按[库位规则](../../docs/architecture/STORAGE.md)交付载具兼容表。正例覆盖取放、读码、落座、退出，反例覆盖反向、遮码、错盖、超高、过载和占位。任何实物测试另行授权。
- **设备接入前**，设备维护者按[接入清单](../../docs/integration/README.md)交付协议、固件与错误回放。全部适用冲突有关闭证据，排除项在选型表能被拒绝，才能发布该装配的新版本。原 JSON 与历史实验继续引用旧版。

<a id="sources"></a>

## 来源与持续维护

- 仓库原件见 [parts/v1.json](../parts/v1.json)、[instruments/v1.json](../instruments/v1.json)、[review-v1.json](../review-v1.json)、[review-v2.json](../review-v2.json)、[HARDWARE_SPEC.md](../../docs/HARDWARE_SPEC.md)。工作表见 [review.csv](review.csv) 与 [dry-v0.csv](../assemblies/dry-v0.csv)。
- 尺寸与版本见 [SLAS 目录][slas]、[底面 §4][foot]、[高度 §4][height]、[外缘 §4][flange]、[ANSI Standards Action 54(40)][withdraw]、[ISO 4796-1][iso-bottle]、[DIN 168-1][din] 和 [DWK GL 45 第 2 页][thread]。
- 目录实例见 [DWK 裸瓶][bare]、[含盖瓶][cap]、[Micronic][rack]、[INTEGRA][reservoir]、[Opentrons 枪头][tips]及[夹取兼容性][grip]。计量参考 [ISO 23783-1][iso-liquid] 和 [23783-3][iso-report]。数据与协议见 [GS1][gs1]、[SiLA][sila] 和 [LADS][lads]。
- 返回[器材库](../README.md)或[待办 STD-01](../../TODO.md#standards)。

[slas]: https://www.slas.org/education/ansi-slas-microplate-standards/
[foot]: https://www.slas.org/SLAS/assets/File/public/standards/ANSI_SLAS_1-2004_FootprintDimensions.pdf#page=4
[height]: https://www.slas.org/SLAS/assets/File/public/standards/ANSI_SLAS_2-2004_HeightDimensions.pdf#page=4
[flange]: https://www.slas.org/SLAS/assets/File/public/standards/ANSI_SLAS_3-2004_BottomOutsideFlangeDimensions.pdf#page=4
[withdraw]: https://share.ansi.org/Shared%20Documents/Standards%20Action/2023-PDFs/SAV5440.pdf#page=46
[iso-bottle]: https://www.iso.org/standard/63920.html
[din]: https://www.dinmedia.de/de/norm/din-168-1/3361471
[thread]: https://www.dwk.com/media/mageplaza/resource/pdf/DURAN_YOUTILITY_Screw_Cap_GL_45_transparent_PMP_Flyer_EN_LOW.pdf#page=2
[bare]: https://www.dwk.com/duran-original-gl-45-laboratory-bottle-clear-without-screw-cap-and-pouring-ring-500-ml-218014401
[cap]: https://www.dwk.com/duran-original-gl-45-laboratory-bottle-clear-with-screw-cap-and-pouring-ring-pp-blue-500-ml-218014459
[rack]: https://micronic.com/product/micronic-96-1-rack/
[reservoir]: https://www.integra-biosciences.com/global/en/reagent-reservoirs/automation-friendly-reagent-reservoirs
[tips]: https://docs.opentrons.com/ot-2/labware/types/
[grip]: https://docs.opentrons.com/flex/labware/gripper/
[iso-liquid]: https://www.iso.org/standard/76952.html
[iso-report]: https://www.iso.org/standard/76959.html
[gs1]: https://ref.gs1.org/ai/
[sila]: https://sila-standard.com/standards/
[lads]: https://reference.opcfoundation.org/specs/OPC-30500-1
