# P2 自组龙门三项通过公开仿真，32 张正常整单全部归还

2027-01-01，部件与装配复核、停机恢复与连续运行、跨工位运动与防碰撞通过[预设门槛](PROTOCOL.md#gates)。冻结后验证 1,002 例，576 例正常完成，426 例按预期停机。记录包括单次、连续五单批次和整单三种单位。没有采购、接通真实设备或执行隐藏评估。

[验收结果](#results) · [装配复核](#parts) · [停机与连续运行](#resume) · [跨站路线](#routes) · [学习对照](#learning) · [复现](#run) · [来源](#refs)

<a id="results"></a>
## 正常任务和异常任务各完成多少？

| [独立验证](validation/results.json) | 正常完成 | 异常拦截 | 统计单位 |
|---|---:|---:|---|
| A 部件与装配复核 | 192/192 | 192/192 | 每套模拟装配 |
| R 停机恢复与连续运行 | 160/160 | 96/96 | 每批计划 5 单，发生未决动作即停批 |
| C 跨工位运动与防碰撞 | 192/192 | 96/96 | 带盒往返，异常在起步前拦截 |
| F 三项联调 | 32/32 | 42/42 | 每张独立工单 |

每个正常组要求至少 95% 完成。所有故障组都要在指定环节拦截，不得重复执行或错误结单。整单走完装配复核、带盒去程、双秤复核、门屉和翻盖操作、带盒返程。32 单中 16 单包含模拟重启。[74 张工单](orders.csv)里另有 12 张在起点停止，30 张留在设备端，含临界超重、回扣过紧、记录丢失、未释放和返程占用各 6 张。两次带盒运动的时间之和不含设备操作和等待。

<a id="parts"></a>
## 哪些部件可以沿用，哪些仍需确认？

[33 行复核清单](parts.csv)沿用 [diy-v1.csv](../../../library/assemblies/diy-v1.csv) 的 D01–D15，展开 D16 的复用项，移除旧整机 A01，沿用 WPG 100-090 与夹指。按 P1 双通道假设把 A06 列为两套，另列 10 g 参考件、模拟门屉和空翻盖件。D15 与 C02 的保护范围可能重叠，询价时须合并核对。候选料号来自仓库，库存、现行图纸和适配尚未复核。

- [静态几何检查](fit.json)按[B 版](../../../library/assemblies/diy-layout-b.json)的 980 mm 轨距计算，27 个矩形实体共 351 对。未发现穿透，29 对表面相接，含装配接触。最小正间距为指尖与台面 2 mm，其次是横梁与拖链占位 5 mm。总包络为 1,300 × 1,150 × 1,111 mm。
- [到件模拟](assembly.py)覆盖标称、安装误差和首次缺读。检查轴型号与数量、行程与速度、夹爪编号、双 Y 反馈、轨距、背板孔距、回零、制动和护门确认。孔距 98 mm 来自[夹具图纸摘要](../../../library/assemblies/bench-v1-cad.json)，孔距 ±0.2 mm、轨距 ±1 mm 是本轮模拟判据。
- 询价前由机械负责人拿正式安装图复核孔系、移动质量、偏载、挠度、垂直安装和线缆实际弯曲范围。电气负责人另审保护与复位。几何模型不支持据此认定实物可装或安全。

<a id="resume"></a>
## 怎样避免重启后重复执行？

[控制程序](recovery.py)在模拟设备执行前持久化动作号和空盒身份。丢回执时只查询原动作，最多追加 4 次。结果、释放许可、动作号、版本、身份与控制权一致才记账。断联、丢记录、错盒、旧回执、归属冲突、未释放、缺结果和急停都会阻止下一单。

160 批正常测试合计完成 800 个模拟交接，覆盖常规、丢回执、重启、延迟与重复回执各 32 批。[完整日志](validation/rows.jsonl.gz)保留异常批的中断位置。连续测试只模拟交接协议，未连续运行机械臂。单张整单另调用 [P1 称量](../../p1/v1/mass.py)与[门屉翻盖](../../p1/v1/device.py)。

另做了[子进程退出测试](../../../tests/test_p2.py)。设备动作已经写入 SQLite 后让客户端退出，重新打开时先冻结新单，再经[离线核对](../resume.py)补记原回执。重复核对不会发出动作。该测试在冻结验证之外，客户端和设备用同一数据库的两张表，未验证物理断电、设备网络分区和停机后的重新定位。

<a id="routes"></a>
## 如何检查两个路径点之间的碰撞？

![四组最长去程，左上直达，右上上跨，下方为前绕与后绕。实线为工具中心，阴影为障碍。](routes.svg)

图取自[验证原始记录](validation/rows.jsonl.gz)，每组选用时最长的去程。上排侧视，下排俯视，位置为示意投影。净距由[连续扫掠计算](transit.py)获得。

按 5 mm 最低外部障碍净距检查各段的移动实体和空盒。直达、上跨、前绕、后绕各验证 48 次往返。上跨组最小净距 8 mm，两组绕行最小净距均为 9 mm。封路、占用、越界、旧地图、规划后地图变化和低顶干涉各 16 次，均未发起移动。

采用轴向直线段和静态矩形障碍，出发前复核地图版本。门架横移和工具偏置按 B 版建模。空盒从已夹持的转运高度开始，未重演抓放接触。时间按分段速度与加减速估算。尚未覆盖运行中突然闯入、传感器视野盲区或动态制停。

<a id="learning"></a>
## 启发式改写解决了哪些失败？

三版各配对运行 188 例，共 564 例开发记录。表中每格依次为正常完成和异常正确拦截。基线中保护层挡住的危险提议均计失败。

| 开发记录 | A 装配 | R 连续批 | C 往返 | F 整单 |
|---|---|---|---|---|
| [基线](base/results.json) | 4/12，36/48 | 8/20，20/32 | 4/16，12/24 | 0/8，0/28 |
| [首轮改进](adaptive/results.json) | 12/12，48/48 | 20/20，32/32 | 16/16，24/24 | 8/8，28/28 |
| [冻结候选](corridor/results.json) | 12/12，48/48 | 20/20，32/32 | 16/16，24/24 | 8/8，28/28 |

基线单帧判断漏查双驱偏差，回执未核归属，直达路线穿过障碍。第一轮改用多帧复核、原动作查询和包络规划。低障碍组仍全走侧道。第二轮在时限与净距允许时优先上跨，减少占用相邻通道。开发分数未进一步提高，未验证多车吞吐量。

<a id="run"></a>
## 如何复核？

在仓库根目录使用[冻结环境](validation/freeze.json)运行。前四条校验输入和日志并重算判分，后三个演示不计入验证。演示中 completed 表示完成，met_expectation 表示符合预期，正确停机时两者不同。

```sh
.venv/bin/python -m experiments.p2.v1.run audit base
.venv/bin/python -m experiments.p2.v1.run audit adaptive
.venv/bin/python -m experiments.p2.v1.run audit corridor
.venv/bin/python -m experiments.p2.v1.run audit
.venv/bin/python -m experiments.p2 --mode restart
.venv/bin/python -m experiments.p2 --mode record_lost
.venv/bin/python -m experiments.p2 --task C --mode front
.venv/bin/python -m pytest -q tests/test_p2.py
```

<a id="refs"></a>
## 方案、代码和原始记录

[PROTOCOL.md](PROTOCOL.md) · [run.py](run.py) · [score.py](score.py) · [review.py](review.py) · [flow.py](flow.py) · [export.py](../export.py) · [base.py](policies/base.py) · [adaptive.py](policies/adaptive.py) · [corridor.py](policies/corridor.py)

[base/freeze.json](base/freeze.json) · [adaptive/freeze.json](adaptive/freeze.json) · [corridor/freeze.json](corridor/freeze.json) · [validation/freeze.json](validation/freeze.json) · [validation/sample.json](validation/sample.json) · [validation/rows.jsonl.gz](validation/rows.jsonl.gz) · [validation/results.json](validation/results.json)
