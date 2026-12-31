# 首台共用部件清单与装配复核 · 一套三轴龙门配两套夹指

2027-01-01，建议先用一套直角坐标机械臂、一台平行夹爪和两套手动更换的夹指，覆盖空盒、分拣件、四种空管和两种空板。方销和撬头保留专用接触面。**可按货号询价，暂不能按图投产。** [换件开发复测](../../experiments/standard_parts/v1/README.md)发现双件分拣超时，实物最低夹力与仿真反馈也尚未对齐。

跨台送取可另选 [arm-v1 六轴臂与水平滑台](arm-v1.md)，按需复用原夹爪与工位座。此处继续记录原龙门版本。

[17 项物料表 CSV](bench-v1.csv) · [询价清单](#buy) · [自制图与安装](#make) · [任务共用关系](#routes) · [装配验收](#check) · [来源](#sources)

<a id="buy"></a>

## 哪些部件可直接询价？

按一台工作台估算，详见[物料清单](bench-v1.csv)。厂家列出型号或销售入口，未确认库存、交期、配件齐套性和现场安装条件。龙门套装已含三台控制器，轴和控制器无需重复列购。

| 物料与数量 | 询价依据 | 本版采用的范围 |
|---|---|---|
| XYZ 龙门 1 套 | [igus RG-0014][igus]，选 [RBTX-IGUS-0097 含三台 D1][kit] | 行程 500 × 500 × 200 mm，目录负载 10 kg，重复定位 ±0.5 mm。X 为两条同步 ZLW-1040，Y 为 ZLW-1080，Z 为 SHT-12、TR10×2 丝杆。核对套装电机、编码器、线缆和三轴同步 |
| 平行夹爪 1 台 | [WEISS WPG 100-090，5120022][wpg] | 110 × 46 × 70 mm、750 g、总行程 90 mm、夹持力 12–100 N，摩擦抓持目录值 0.8 kg。24 VDC、Ethernet。单指上限 100 mm、300 g、250 mm/s。原 [WSG 正退市][phase]，保留[旧装配](dry-v1.md)作对照 |
| 相机 1 台、空盒 2 只 | [Logitech C920s][cam]、[Hammond 1551GBK][box] | 盒外包络 50 × 35 × 20 mm，分别贴目标和对照标签。DH1 采用 640 × 360 顶视。分拣与偏心抓取仍用原相机模型，须按工位重标定 |
| 腕力模块 1 套，按需 | [ATI Mini45 SI-145-5][ati] | [v3 参数](../../experiments/contact/v3/parts.toml)采用直径 45 mm、高 15.7 mm、91.7 g。仅空管与空板模型含该模块。腕力、指力和电机力分通道记录 |
| 固定秤 1 套，计量站选配 | [WXS204S/15，11121023][wxs] | [器械库](../instruments/v1.json)暂列 220 g、0.1 mg。按夹具、容器和内容物的毛重筛查。工具秤与独立参照另核 |
| 空件各 1 件起 | [六份原厂尺寸图及散列](../../experiments/contact/v3/sources.json) | Safe-Lock 1.5、2.0 mL，锥管 15、50 mL，96、384 孔空板。按货号逐件复核盖、外裙、标签和接触高度 |

<a id="make"></a>

## 哪些简单结构可以共用？

[厂家图纸第 1 页][drawing]标出背面 M5 孔的水平间距 98 mm、相对中心线偏置 16 mm，滑块上两 M3 孔距 10.5 mm、螺纹深 5.5 mm，两列滑块相隔 23 mm。原 [interface78](../parts/v1.json) 为 78 × 74 × 6 mm，沿原轴向放不下 98 mm 孔距。下表按[设计假设](bench-v1-cad.json)建模，孔向按对应安装面复核。

| 概念件及用量 | 尺寸与复用方式 | 待复核 |
|---|---|---|
| [背板](../../experiments/standard_parts/v1/cad/back.step) 1 块 | 116 × 54 × 8 mm，两个直径 5.5 mm 通孔 | 只有夹爪侧孔位。龙门侧、定位销、线缆及腕部转接待定。v3 动力学仍用 10 mm 简化转接块 |
| [平指](../../experiments/standard_parts/v1/cad/flat.step) 2 件 | 长 60 mm，接触段厚 7、宽 20 mm。另一件绕 Z 轴转 180° | 核对盒壁变形、摩擦与开度。指根尺寸不同于接触段 |
| [阶梯指](../../experiments/standard_parts/v1/cad/step.step) 2 件 | 长 60 mm，杆截面 6 × 16 mm，内台阶 5 × 16 × 7 mm。另一件同样转 180° | 空板外裙宽 85.48 mm，夹取上缘宽 81.5 mm，张开目标 91.5 mm，距软件上限只有 0.5 mm。偏角、偏心及公差须联合复核 |
| [方销](../../experiments/standard_parts/v1/cad/pin.step) 1 件 | 10 × 10 × 60 mm，端部倒角 0.8 mm，配 12 mm 方孔试座 | 试座单边名义间隙 1 mm。仿真销固定在工具中心，实物销座与防松待设计 |
| [固定撬头](../../experiments/standard_parts/v1/cad/blade.step) 1 件 | 复用 v5 厚 4 mm、头部半径 2 mm 的撬头与 v7 [管架](../../experiments/contact/v7/rack.step)、[弹片](../../experiments/contact/v7/leaf.step) | 专用换装，限翻盖。旋盖需独立旋转与扭矩检测 |
| 空盒座 3 块 | [70 × 80 × 4 mm，A、B、C 三座](dry-v1.md#fit)，更换标签和定位内衬 | 朝向、挡边遮挡、反装与退出空间。瓶托与板座独立定位 |

两种夹指都采用错位安装耳。按闭合跨度 45 mm 和滑块宽 17 mm 推算中心偏置 14 mm，需向厂家复核。初版在净距 4、6 mm 时指肩贴到对侧安装耳。指肩让出 1 mm 后，[每套检查 91 个开度](../../experiments/standard_parts/v1/cad/checks.json)。刚体对称平移时每两次检查的相对位移为 1 mm，任一中间位置到最近样点最多 0.5 mm。据样点最小距离 1 mm 推得名义下界 0.5 mm。这里只核对两指互碰。紧固件、定位销、基爪突出、挠曲、材料、实测质量和加工公差未计入。接触仿真采用简化直杆和指垫，未导入安装耳。

<a id="routes"></a>

## 每个分项如何使用统一规格？

[bench-v1.json](bench-v1.json)是新开发入口的规格表。X 向右、Y 向桌后、Z 向上，指尖下缘中点为工具基准。配置用 mm、g、N、mm/s，Python 动作接口用 m 和全开度。拟设闭合时每侧外移 2 mm，净开度 4–94 mm，两端各留 2 mm，指令范围 6–92 mm。**净距和夹力均待实测。** XY 每轴限 120 mm/s，Z 限 18 mm/s（[丝杆上限 20 mm/s][igus]），每指 25 mm/s。XYZ 目标范围为 ±250、±250、2–200 mm。各旧工位继续取更窄的交集。

| 分项 | 共用件与例外 | 目前接入深度 |
|---|---|---|
| T01 双件、T01-G、DH1 | 平指。前两项保留 72 mm 开度上限，DH1 用三座 | 已换几何、质量和指令限速，原夹爪驱动参数与相机各自保留 |
| T01 空耗材 | 阶梯指，管与板分别用内衬 | 六种空件运行接触仿真，仍用 v3 腕部模型 |
| T02-D | 共用轴、平指张开，中央方销探测 | 运行原工装公差、延迟和力限 |
| T03 固定杯、P 系列、整站 | 共用固定接收端核重接口。移动计量头单独换装，坐标平移 (−150, −150, 2) mm | 固定称量只测接口，v5 重排行程时间。给料器、工具秤和接收秤分别校验 |
| T05 翻盖 | 单片撬头，假设铰链高 55 mm | 局部模型逐步限速，未模拟整机干涉。v4 旋盖、摇臂留作独立方案 |
| T06 | 桌面交接走 DH1，150 mm 方托超出开度，仓储保留货叉 | 只对多层旧记录检查交接。换位重定位待建模 |
| T04、T07、T08 | 预留空件运动、独立计量和工单回执 | 尚无完整可替换模型，未定义的组合拒绝派发 |

<a id="check"></a>

## 哪些条件满足后才能定型？

1. 机械负责人在询价前核实两面孔系、开闭方向、指尖实际净距、叠高、工具重量与偏载。按仿真假设，夹爪、双指、腕部和转接件合计 1,056.7 g，未含工件与线缆。总重低于目录负载仍须核查力矩。对应 [S01、S03、S08、S11–S13][queue]。
2. 控制和安全负责人在实机评审前核实低力控制、编码器与受力反馈、急停、限位、限流、互锁、断联停止和恢复条件。仿真单侧驱动力上限分别为 5、6、12 N，不能换算成厂商标称夹持力。严禁为匹配产品下限而放宽旧保护。
3. 计量与仓储负责人在联调前分别关闭 [S02、S04–S07、S09–S10、S14–S19][queue] 的适用问题。整站仍需独立到位与身份测量，缺回执、错件、超量程或异常接触时暂停交接。19 项均保留待核，实机运行须另获授权。

<a id="sources"></a>

## 来源与版本

- [igus RG-0014][igus]、[RBTX 中国套装][kit]、[WEISS WPG 技术表][wpg]、[wpg100-090_customer_drawing.pdf][drawing]、[WSG 退市公告][phase]。2027-01-01 复核，图纸摘要见 [bench-v1-cad.json](bench-v1-cad.json)。
- [dry-v0.csv](dry-v0.csv)、[dry-v1.md](dry-v1.md)、[器械库 v1.json](../instruments/v1.json)、[零件库 v1.json](../parts/v1.json)、[review.csv][queue]、[开发预案](../../experiments/standard_parts/v1/PROTOCOL.md)和[复测与任务顺序](../../experiments/standard_parts/v1/README.md)。

[igus]: https://www.igus.com/product/dle-rg-0014?artnr=DLE-RG-0014-01
[kit]: https://rbtx.igus.cn/zh-CN/components/robots/room-linear-robot-workspace-500-x-500-x-200mm/with-three-d-one-motor-controller
[wpg]: https://weiss-robotics.com/en/servo-electric/wpg-series/
[drawing]: https://weiss-robotics.com/en/servo-electric/wpg-series/?_hash=KnF_IZXdN4thdR9rbTdKGu_xwtVL7eqP3FYT_JR3-Lk&ctx=a%3A1%3A%7Bs%3A2%3A%22id%22%3Bi%3A14982%3B%7D&d=attachment&f=wpg100-090_customer_drawing.pdf&p=downloads%2Fwpg%2Fwpg100-090_customer_drawing.pdf#page=1
[phase]: https://weiss-robotics.com/en/blog/entries/pioniergeist-greift-weiter-vom-wsg-zum-wpg/
[cam]: https://www.logitech.com/en-us/shop/p/c920s-pro-hd-webcam
[box]: https://www.hammfg.com/part/1551gbk
[ati]: https://www.ati-ia.com/products/ft/ft_models.aspx?id=Mini45
[wxs]: https://www.mt.com/ca/en/home/products/Industrial_Weighing_Solutions/high-precision-weigh-sensors/weigh-module-wxs204s-15-11121023.html
[queue]: ../standards/review.csv
