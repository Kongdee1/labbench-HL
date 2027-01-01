# 自组龙门选型与布置 B · 四根成品模组覆盖 700 × 500 × 240 mm

2027-01-01，建议先向供应商询价四根上银 KK 丝杆模组、四套松下伺服和一套同步控制器。X 横梁、双 Y 支撑和 Z 转接板按桌面定制，沿用两套夹指。**有效行程按单桌暂定，电机和线缆计入后需预留至少 1300 × 1150 × 1111 mm 的概念包络。** 还要另加防护、维护和电柜空间。尚未购置或操作设备。

[16 项物料 CSV](diy-v1.csv) · [STEP 总体布置](../../experiments/p0/diy/layout.step) · [轴和驱动](#axes) · [空间与速度](#space) · [询价顺序](#buy) · [来源](#sources) · [仿真验收](../../experiments/p0/diy/README.md)

<a id="axes"></a>

## 哪些买现成件，哪些需要自己配？

成品模组集成导向和丝杆。选择两侧驱动 Y 轴以支承横梁，增加一套电机与驱动器。两边必须能独立回零、比较实际位置、失配停机。四个伺服通道控制三个平移自由度。龙门代替旧物料表的 A01，夹爪、相机、夹指与工装继续沿用[共用件表](bench-v1.csv)。

| 方向 | 模组与数量 | 模组长度 / 厂商最大行程 | 拟用行程 / 两端各余 | 设计最高指令速度 |
|---|---|---|---|---|
| X 横移 | [KK8620P940A1F0][x] × 1 | 1040 / 794 mm | 700 / 47 mm | 200 mm/s |
| Y 纵移 | [KK8620P740A1F0][y] × 2 | 840 / 594 mm | 500 / 47 mm | 200 mm/s |
| Z 升降 | [KK6010P400A1F0][z] × 1 | 470 / 300 mm | 240 / 30 mm | 120 mm/s |

按[KK 目录][catalog]的 20、20、10 mm 导程，假设直联，目标转速依次为 600、600、720 r/min。型号与质量来自上表，三种模组本体分别为 11.6、10.4、3.0 kg。单根轴的负载、速度或重复定位指标不能直接当作整机指标。

- X、双 Y 询价 [MSMF042L1U2M][horizontal] 各一台，Z 询价带保持制动的 [MSMF042L1V2M][vertical] 一台。均按 400 W、60 mm 法兰比选。四套驱动暂选厂商适配表中的 MBDLT25SF。控制选 [FP7 AFP7PP04L 四通道定位单元][plc]，另配 CPU、电源和 I/O。整套兼容、供货地区、脉冲反馈、双驱纠偏和安全回路须供应商确认。
- 横梁需承受至少一根 X 模组、一根 Z 模组和两台电机的相关运动载荷。要求供应商按实际移动质量、偏心距离、加减速、急停和占空比核算允许惯量、丝杆寿命、制动与挠度。400 W 仅为询价候选。厂家明确[保持制动器不能用于运动中刹车][vertical]，垂直安装另审断电防坠和独立保护。
- 拟自制台架、加强件及转接板。用[总体布置](../../experiments/p0/diy/layout.step)核查位置，用[夹指与方销概念图](bench-v1.md#make)核查接触面。采购安装孔、轴径、联轴器、电缆和定位销须按正式图纸定版。

<a id="space"></a>

## 调工作区与速度时怎么查余量？

工作台中心为原点，X 左右、Y 向后、Z 向上。按 [B 版布置](diy-layout-b.json)，台面 1200 × 1000 mm，双 Y 轴中心距 980 mm，横梁长 1120 mm。工具向前偏 165 mm，工具中心拟用 X 为 ±350 mm、Y 为 −415 至 +85 mm、Z 为 2–242 mm。新有效平面比原 500 × 500 mm 大 40%。工位布局须按偏置后的真实中心摆放。

初稿 [diy-v1.json](diy-v1.json) 的轨距 880 mm 只剩 6.5 mm 横向空间，800 mm 高度预算也容不下电机和拖链。**机械布置使用 B 版**，轨距改为 980 mm，侧向名义余量增至 56.5 mm，规划净高暂按 1200 mm。两版运动研究都只采用局部工位，未验证整机变形。STEP 包含 27 个简化实体，分别标示固定件、运动件、电机、工具和线缆预留。已回读检查实体有效性。按八角极限位置估计外边界，未包含护罩、电柜、实际弯曲半径、全行程碰撞和加工孔系。

以下命令只核算空间与速度，不会写入设备或覆盖验证配置。示例依次输入 XYZ 可用行程和最高指令速度，单位 mm、mm/s。

```sh
.venv/bin/python -m experiments.p0.diy.estimate --space 700 500 240 --speed 200 200 120
```

[核算程序](../../experiments/p0/diy/estimate.py)将响应距离、匀减速距离和 10 mm 附加余量相加。按假设延时 40 ms、XY 减速度 1800 mm/s²、Z 为 1000 mm/s²，单侧估计分别需 29.11、29.11、22 mm。此项只筛选方案。实际响应和重力轴停车必须独立测量。加大行程或提高速度前要复核端部行程、梁挠度、竖轴坠落、夹持物惯性和所有站点净空。

<a id="buy"></a>

## 先确认哪些事项，再决定下单？

1. 先确认现场净空间、进出方向、供电条件和最大末端总重。向供应商提交[清单](diy-v1.csv)与工况，索取含电机座、联轴器、线束及备件的完整报价，确认 Z 轴能否采用滑块固定、本体移动的布置。
2. 机械负责人复核双侧基准面、横梁变形、安装孔、Z 偏载、极限位置、电缆干涉与维护空间。控制负责人复核四通道同步、反馈丢失、急停、互锁、独立限位和制动。软件中 0.2 mm 偏差只用于逻辑测试，未作为硬件限值。
3. 完成机械和电气评审且另获硬件授权后，才安排无载标定、失联保护验证与干式空件测试。所有实测差异须另建装配版本。本次没有发出采购或实机指令。

<a id="sources"></a>

## 厂商资料与设计原件

- [HIWIN KK 系列][kk]、[Single_Axis_Robot-E-1.pdf][catalog]、[X 轴][x]、[Y 轴][y]、[Z 轴][z]。
- [水平电机][horizontal]、[升降电机与适配驱动表][vertical]、[FP7 定位单元][plc]。2027-01-01 核对公开规格，库存、含税价格及当地保修待核。
- [运动配置](diy-v1.json)、[布置 B](diy-layout-b.json)、[layout.py](../../experiments/p0/diy/layout.py)、[独立验证结果](../../experiments/p0/diy/validation/results.json)。

[x]: https://www.hiwin.de/en/Products/Precision-axes-%26-precision-systems/Precision-axes-KK-KF/KK/KK8620P940A1F0/p/10.00035
[y]: https://www.hiwin.de/en/Products/Precision-axes-%26-precision-systems/Precision-axes-KK-KF/KK/KK8620P740A1F0/p/10.00034
[z]: https://www.hiwin.de/en/Products/Precision-axes-%26-precision-systems/Precision-axes-KK-KF/KK/KK6010P400A1F0/p/10.00018
[horizontal]: https://industry.panasonic.com/ap/en/products/motor/fa-motor/ac-servo/number/msmf042l1u2m
[vertical]: https://industry.panasonic.com/ap/en/products/motor/fa-motor/ac-servo/number/msmf042l1v2m
[plc]: https://industry.panasonic.com/global/en/products/fasys/plc/option/number/afp7pp04l
[catalog]: https://www.hiwin.com/wp-content/uploads/Single_Axis_Robot-E-1.pdf#page=18
[kk]: https://www.hiwin.tw/products/single_axis_robot/kk.aspx
