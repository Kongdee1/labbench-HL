# 单盒搬运首台选型 · 龙门与空盒有货号，夹爪须先核对供货期

2026-12-31 核查。DH1 仿真以 igus RG-0014 龙门、WEISS WSG 50-110 平行夹爪、Hammond 1551GBK 空盒和 Logitech C920s 顶视相机为参照。龙门可选三台 D1 控制器套装，夹爪正在退市。采购前应先确认同型号交付与维护条件。下列价格为网页观察值，未询价、下单、接线或实测。

[可购件](#parts) · [规格与仿真](#model) · [自制件和待核项](#fit) · [验收顺序](#checks) · [原始资料](#sources) · [往返验证结果](../../experiments/dry_handoff/v1/README.md)

<a id="parts"></a>

## 哪些零件有明确的采购入口？

| 部件和用量 | 厂商货号与采购依据 | 选型边界 |
|---|---|---|
| 三轴龙门 1 套 | [igus DLE-RG-0014-AC-500-500-200][gantry]。[RBTX 中国不带控制器版][bare] RBTX-IGUS-0100，44,796.60 元。[含三台 D1 版][kit] RBTX-IGUS-0097，65,674.60 元 | 两套是互斥选项。网页均列一般交期 3 周，未含增值税、运费。优先向厂商确认套装内电机、编码器、线缆和驱动版本 |
| 平行夹爪 1 台 | [WEISS WSG 50-110][wsg]，5120008。厂商提供询价入口，价格、库存和本地交期待核 | [厂商退市通知][phase]将最后下单日定为 2027-12-31，已不推荐用于新设计。仅在可确认交付及备件时按本轮配置评审 |
| 无凸缘黑色 ABS 空盒 2 只 | [Hammond 1551GBK][box]，一只贴青标，一只贴黄标作占位及错件对照。[DigiKey 中国][dk]列厂方库存，单件档 28.31 元/只 | 采购页提示人民币订单有最低金额。使用带盖装配，不能把带法兰版的占地代入 |
| USB 顶视相机 1 台 | [Logitech C920s Pro HD][cam]，美版 [960-001257][sku]。美国官方商店显示有货，54.99 美元/台 | 地区版货号、税费和本地供应待核。无独立判分相机、安装架和照明的报价 |

**替代件要另开装配版本。** [WEISS WPG 100-090][wpg]（5120022）可作在产系列比选，行程 90 mm、夹持力 12–100 N、机体 110 × 46 × 70 mm、质量 750 g。最低夹持力、尺寸、接口和质量都与本版不同，需重新核对轻盒变形、相机遮挡和指尖净开度，重新运行验证。未将 WSG 成绩转给 WPG。

以上仅列可核实的单项参考价。夹具、保护系统、工装和标定尚未报价，不能据此计算整机预算。

<a id="model"></a>

## 哪些规格进了仿真，哪些仍是假设？

| 部位 | 对应实物规格 | [DH1 公开接口][task]采用的边界 |
|---|---|---|
| 龙门 | [厂家产品页][gantry]工作空间 500 × 500 × 200 mm，负载上限 10 kg，重复定位 ±0.5 mm，Z 轴丝杆最高 20 mm/s。产品概述列 XY 最高 1 m/s，配置选项和[销售页][bare]速度字段列 0.5 m/s | X、Y 各 ±250 mm，指尖底缘 Z 为 2–202 mm。XY 指令最大变化率 120 mm/s，Z 为 18 mm/s，均由项目选取。安装零位、加速度、负载速度曲线待核。重复定位不能直接代表绝对定位误差 |
| 夹爪 | [WSG 50-110][wsg]机体 146 × 50 × 97 mm、1.2 kg，总行程 110 mm、夹持力 5–80 N、手指速度上限 420 mm/s。单指最长 170 mm、最重 300 g，摩擦抓持工件上限 0.8 kg | 指尖净距 2–110 mm，开度目标变化率 60 mm/s。每侧伺服刚度 2,500 N/m、力限 6 N 是接触模型假设。总行程不能保证实际可开到 110 mm，单指力限与厂家夹持力口径亦须独立核对 |
| 空盒 | [1551G 图纸，第 1 页][drawing]带盖外形 50 × 35 × 20 mm。[DigiKey][dk]重量 14.06 g。[Hammond][box]所列 0.04 lb 是运输重量 | 长边沿 Y、短边沿 X。名义质量按 14.06 g 建模。装好盖、螺钉和标签后仍需称重。简化刚体未验证圆角、外壁拔模斜度、局部变形或触点摩擦 |
| 视觉 | [C920s][cam] 1080p 或 720p，30 帧/秒，固定对角视角 78°，具备自动对焦和亮度修正。[快速指南第 3–4 页][guide]列 USB-A | 按 16∶9 等比缩放到 640 × 360，每程只取首帧。相机光心在台面上方 600 mm，垂直俯视。固定安装、无畸变针孔投影与颜色分布均为假设 |

按针孔投影估算，垂直视角为 2 × arctan(tan 39° × 9 / √337)，约 43.31°。台面视野约 847 × 476 mm，即约 1.32 mm/像素。**纵向无法拍全 500 mm 行程。** 目前三座中心均在 Y 方向 ±70 mm 内，工单中心在 Y = 165 mm。安装后仍需检查横梁、线缆和夹爪在停车位是否挡住色标。标定时分别核对盒盖和座面两个高度的投影。

<a id="fit"></a>

## 还需定制和验证哪些部件？

- **指端与转接板。** 两根指端各厚 7 mm、宽 20 mm、长 55 mm。按实物基爪孔位核对装配、质量、弯矩、净开度与退出空间。夹爪机体和手指名义高度合计 152 mm，安装图还应计入接口重叠或突出、转接板和线缆回弯。
- **三块平座与标签。** 每块 70 × 80 × 4 mm，座标 36 × 10 mm，沿 +Y 偏 32 mm。盒盖标签 24 × 30 mm，工单色块 50 × 30 mm。居中无偏航时，盒子上沿与座标近边仅相隔 2 mm，初始偏移和旋转可能挡住标签。核对材料、光泽、颜色重现和贴附误差。
- **控制与反馈。** [D1][d1]具备 CANopen、Modbus TCP 网关等上位接口。[WSG][wsg]提供 TCP/IP 上的 GCL。需另核多轴同步、命令队列、编码器反馈、通讯时延和断联行为。本轮观测不使用腕力或模拟器真值。
- **独立测量与保护。** 须另选侧视或到位测量、独立急停、限位、限流、防碰和互锁，核对结构与控制回路。模拟限力值不能作为实物安全设定。具体器件须在明确负载、供电和风险审查后选型。

<a id="checks"></a>

## 哪些问题关闭后才可比较实物表现？

1. 机械负责人在定型前确认实际货号、图纸修订、安装高度和全行程净空。控制负责人对照[规格复核记录 S01、S13][review]，逐轴核实指令与反馈。
2. 获得独立硬件授权后，评估负责人记录空盒尺寸质量、夹持面、摩擦、相机内外参、可读率、位置误差及控制延迟。标定样本与迁移试验样本分开保存。
3. 将实测参数与本表差异归档，新建装配版本。协议和保护复核通过后才可按[迁移验收方案][transfer]安排获授权的干式试验。更换硬件或调过策略的结果单列。

<a id="sources"></a>

## 原始资料与仓库记录

- [igus 三轴型号页][gantry]、[RBTX-IGUS-0100][bare]、[RBTX-IGUS-0097][kit]、[dryve D1][d1]。
- [WEISS WSG 技术表][wsg]、[WSG 退市公告][phase]、[WPG 技术表][wpg]。
- [Hammond 1551GBK][box]、[1551GBK.pdf][drawing]、[DigiKey 284761][dk]。
- [C920s 官方商店][cam]、[C920s 美版货号][sku]、[c920s-web-qsg.pdf][guide]。
- [dry-v0.csv](dry-v0.csv)、[器械目录](../instruments/v1.json)、[DH1 TASK.md][task]、[规格复核表][review]、[首台迁移方案][transfer]和[授权边界](../../docs/HARDWARE_SPEC.md#hardware)。

[gantry]: https://www.igus.com/product/dle-rg-0014?artnr=DLE-RG-0014-01
[bare]: https://rbtx.igus.cn/zh-CN/components/linear-robots/room-linear-robot-workspace-500-x-500-x-200mm/without-motor-controller
[kit]: https://rbtx.igus.cn/zh-CN/components/robots/room-linear-robot-workspace-500-x-500-x-200mm/with-three-d-one-motor-controller
[d1]: https://www.igus.com/product/D1?articleid=61125
[wsg]: https://weiss-robotics.com/en/servo-electric/wsg-series/
[phase]: https://weiss-robotics.com/en/blog/entries/pioniergeist-greift-weiter-vom-wsg-zum-wpg/
[wpg]: https://weiss-robotics.com/en/servo-electric/wpg-series/
[box]: https://www.hammfg.com/part/1551gbk
[drawing]: https://www.hammfg.com/files/parts/pdf/1551GBK.pdf#page=1
[dk]: https://www.digikey.cn/zh/products/detail/hammond-manufacturing/1551GBK/284761
[cam]: https://www.logitech.com/en-us/shop/p/c920s-pro-hd-webcam
[sku]: https://secure.logitech.com/en-us/shop/p/c920s-pro-hd-webcam.960-001257
[guide]: https://www.logitech.com/assets/65985/c920s-web-qsg.pdf#page=3
[task]: ../../experiments/dry_handoff/v1/TASK.md
[review]: ../standards/review.csv
[transfer]: ../../docs/transfer/README.md
