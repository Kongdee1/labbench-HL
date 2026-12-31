# 跨工作台机械臂选型 · 先布置交接点，再决定要不要滑台

2027-01-01，建议多台设备间的空件周转优先评估一台固定式六轴臂。把装卸位放到靠近机械臂的一侧，称量与精密工装留在本站。已有龙门可继续使用。新建工位若只需收发空盒，可以先用固定座，暂缓重复购置龙门。实际台距、设备外形、预算和节拍均待核实。

后续[七项接触仿真与整单](../../experiments/arm_tasks/v1/README.md)使用固定基座。建议在询价前核查本站方销座标记及读头，这两项是新增仿真假设，尚未计入下文的七项增补清单。

[三维回放](../../experiments/arm_reach/v1/index.html) · [分工](#roles) · [候选件](#parts) · [操作环节](#flow) · [现场核对](#site) · [来源](#sources)

<a id="roles"></a>

## 哪种结构更适合现有任务？

| 工作 | 建议结构 | 关键取舍 |
|---|---|---|
| 规则阵列、单台垂直取放 | 现有 [XYZ 龙门](bench-v1.md) | 轴与台面方向一致，固定姿态更容易复用标定。当前行程仅 500 × 500 × 200 mm，Z 轴目录上限 20 mm/s。可另评长行程龙门 |
| T01 分拣、DH1 空盒及 T06 跨台交接 | 固定六轴臂与各台定位座 | 通过肩、肘和腕转动伸展，能调整入射方向。近基座、远端伸直或腕轴重合附近可选姿态会减少，须查肘部扫掠和退路 |
| 同排工作台相隔较远 | 六轴臂加水平第七轴，或调整交接位 | 滑台移动整个基座。增加回零、到位、拖链、禁入区和故障恢复。若只需直线输送，可比较托盘输送和固定交接 |
| T02 精密插入、T03 称量、T05 翻盖 | 本站定位治具与专用工具 | 六轴臂先负责送取。夹紧、卸载、称量稳定和回扣仍需各自验收。侧面设备口可另试空工具进退 |

[示例计算](../../experiments/arm_reach/v1/README.md#results)表明，交接点在基座前方 600 mm、相邻间距 800 mm 时，固定六轴臂能找到连续姿态。间距增至 1,400 mm 时，示例需将基座向两侧各移动 600 mm 才能按同一相对路径复现。该行程是可行示例，未搜索最小值。共用一台机械臂还会形成排队，比较方案时同时统计每小时合格交付数、等待和故障停机范围。

<a id="parts"></a>

## 哪些部件可以复用，哪些需要另配？

[七项增补清单](arm-v1.csv)沿用[原物料表](bench-v1.csv)的列和部件编号体系。可先询价 R01、R02、R04、R05、R07，R06 复用三座。R03 只在固定底座覆盖不足时评估。可采购性按厂家目录记录，未核库存和价格。

| 候选 | 已核资料 | 本版处理 |
|---|---|---|
| R01 [UR12e-1300][product] | [名义臂展 1,300 mm、最大负载 12.5 kg、位姿重复性 ±0.05 mm、六关节各 ±360°][spec] | [部件定义](../instruments/ur12e-v1.json)与[三维模型](../models/ur12e-v1.js)已入库。重复性无法代表跨台绝对定位误差 |
| R02 / R03 基座 | [机器人底座直径 190 mm、含线缆质量 33.5 kg][sheet]。[Ewellix SLIDEKIT 2.0][slide] 目录最大行程 3 m | 分开评估固定座和滑台安装。1,200 mm 为本次模拟有效行程，具体订货长度、控制器版本、联合停机和安装高度待核 |
| A02、B02、B03 夹爪与手指 | [WPG 100-090][wpg] 与两套可换指 | 只试算平指。假定转接件 20 mm、125 g，工具长 150 mm，连同 50 g 空盒共 1,015 g。未计线缆、腕力模块和快换器。仍须按重心与惯量复核 |
| R04 转接 | [臂端 ISO 9409-1-50-4-M6][sheet]。夹爪侧为[两 M5 孔、横向间距 98 mm](bench-v1.md#make) | 需专用转接件。原 B01 只画了夹爪侧，尚不能直接装臂 |
| R05 供电与反馈 | [夹爪 24 VDC、峰值 2.8 A、Ethernet][wpg]。[腕部双针供电标称 2 A、力传感器精度 5.5 N][spec] | 不假定腕口可直接供电，另评独立电源与随动线缆。腕力读数不等于原策略的单指力或电机反馈 |

<a id="flow"></a>

## 一张跨台工单会增加哪些操作？

1. 调度端核对工单、容器、目标空位和通道占用。机械臂先确认工具编号和各站坐标系版本，失配时暂停。
2. 取件端确认释放权。沿指定方向接近，抓持复核后抬升。未确认抓稳时不跨站移动。
3. 规划端分别检查持物姿态、手肘、工具、线缆和返回路径。用滑台时增加收臂、移位许可、停靠确认及坐标更新。回放只画抬升后平移，未模拟收臂和联锁。
4. 接收端确认设备空闲、门锁和接收位。完成落座、松开、撤离与独立回执后再转移控制权。碰撞或回执丢失时先核对实物位置，避免重复派发。

以上是下一轮联调要求。[现有 P0](../../experiments/p0/v1/PROTOCOL.md#flow)分别模拟各站，尚未执行这条完整跨台工单。

<a id="site"></a>

## 首轮设计评审需要哪些尺寸？

布局负责人在定型前提交基座中心、每台实际取放点 XYZ、入口法向、门的扫掠范围、上方净高及台间障碍。优先量取交接点，桌面中心常与设备入口相距很远。机械负责人用完整工具和载荷外形复查最远与最近姿态、台面干涉、回程与掉电保持。控制及安全负责人在任何实机操作前另行评审联锁和人员防护。当前只运行几何计算，未接硬件。

<a id="sources"></a>

## 来源与数据

- 厂家资料包括 [UR12e-1300 产品页][product]、[Technical Specifications UR12e][spec]、[UR12e_techsheet_en.pdf][sheet]、[UR10e/UR12e 连杆参数][dh]、[SLIDEKIT 2.0][slide]、[WPG Series][wpg]。
- 仓库原件包括 [arm-v1.json](arm-v1.json)、[arm-v1.csv](arm-v1.csv)、[bench-v1.json](bench-v1.json)、[bench-v1-cad.json](bench-v1-cad.json) 和 [checks.json](../../experiments/arm_reach/v1/checks.json)。

[product]: https://www.universal-robots.com/products/ur12e-1300/
[spec]: https://www.universal-robots.com/manuals/EN/HTML/SW10_15/Content/prod-usr-man/complianceUR12e/H_g5_sections/appendix_g5/tech_spec_UR12e.htm
[sheet]: https://www.universal-robots.com/manuals/EN/TechSheets/UR12e_techsheet_pdf_online/UR12e_techsheet_en.pdf
[dh]: https://www.universal-robots.com/articles/ur/application-installation/dh-parameters-for-calculations-of-kinematics-and-dynamics/
[slide]: https://www.universal-robots.com/marketplace/products/01tP40000071NNMIA2/
[wpg]: https://weiss-robotics.com/en/servo-electric/wpg-series/
