# 三台交接位几何试算 · 1.6 m 跨度可用固定六轴臂，2.8 m 示例需移位

2027-01-01，在假设的三站直线布局中，UR12e 固定基座能为相邻间距 800 mm 的空盒路径找到连续姿态。将间距加至 1,400 mm 后，首站无解，加水平滑台后各采样点恢复可达。**这里只验证名义几何。** 未验证整机避障、真实抓持、节拍或现场安全。

后续[六轴臂接触仿真](../../arm_tasks/v1/README.md)已加入空盒、可换工具与被动机构。[九场景回放](../../arm_tasks/v1/index.html)可逐项查看，本文保留早期几何试算。

[打开三维回放](index.html) · [分项证据](#results) · [怎么算](#method) · [复跑](#run) · [来源](#sources) · [选型与物料](../../../library/assemblies/arm-v1.md)

![固定底座前的 A、B、C 三个交接点，工具位于 A 上方](preview.png)

图 1　红色虚线为工具中心路径，字母标出各交接位。截自[三维回放](index.html)的默认场景，外壳与台面为示意。

<a id="results"></a>

## 哪些路线有连续姿态？

按[预案](PROTOCOL.md)各算一次。基座与台面等高，X 向右，Y 向后，Z 向上，单位 mm。A、B、C 的 Y 均为 600，X 分别为负间距、0、正间距。按 A→B→C→B→A 顺序在每站下降到 Z = 12 再抬起。表内计数为同一路线的采样点，不能当作独立试验。各行原始结果见 [checks.json](checks.json)。

| [布局编号](../../../library/assemblies/arm-v1.json) | 场景 | 结果 |
|---|---|---|
| near | 间距 800，横移高度 160 | 189 点均有连续解，最大相邻关节变化 3.31° |
| blocked | A、B 之间增加 200 × 200 × 260 的障碍 | 横移至 (−575, 600, 160) 时工具预留包络与障碍重叠，停止 |
| raised | 同一障碍，横移高度改为 380 | 279 点有连续解，工具预留包络通过指定障碍 |
| wide | 间距 1,400，基座固定 | 首站上方 (−1,400, 600, 160) 无解 |
| slide | 同一远距布局，加 X 向滑台 | 基座在 −600、0、600 三处停靠，增加四次移位。285 点有连续解 |
| side | 空工具朝 +Y，Z = 240，Y 从 730 到 850 再退回 | 11 点有连续解。未验证垂直到水平的姿态切换以及实际入口净空 |

[原龙门](../../../library/assemblies/bench-v1.json)的 X 行程为 500 mm，三站路线需要 1,600 或 2,800 mm，单台无法覆盖。这里只比同一长直线路线的行程，未比较定制长龙门的成本和速度。三站不必各买一台机械臂。可先把设备接收口向中心靠拢，再按现场条件重算。

<a id="method"></a>

## 可达判断包含哪些限制？

- [名义连杆表](../../../library/instruments/ur12e-v1.json)采用厂家标准 DH 参数，即用相邻关节的连杆长度、偏移和扭转角描述姿态。[求解器](kinematics.py)枚举肩、肘、腕部构型，再用正运动学复核每个解。工具从法兰沿本地 Z 伸出 150 mm，计入假设的转接件、夹爪及平指。
- [路径筛查](run.py)每段采样间隔不超过 25 mm，展开相邻关节角后检查 ±360°。排除肘和腕距奇异角不足 5°、腕中心在肩部径向的投影不足 50 mm、关节坐标原点低于台面、相邻采样关节跳变超过 15° 的分支。这些为开发筛选值，不是厂家保护参数。未按时间求解速度、加速度和力矩。
- 障碍底面中心取 (−400, 600, 0)，竖直工具向 X、Y 两侧各预留 80 mm，盒底低于指端 8 mm，上下另留 20 mm。只查指定障碍与工具包络在采样点的重叠，未计算全臂、自碰、线缆或连续扫掠。滑台示例按台面等高假设平移，改变安装高度须重算。
- 下一项由布局与机械负责人导入现场三站的入口坐标、门和周边设备外形。独立检查最远端回撤、近端折臂、负载保持和急停恢复，再提交跨站仿真评审。保留原 [P0 验收边界](../../p0/v1/PROTOCOL.md#flow)。

<a id="run"></a>

## 如何复核计算与重建回放？

在仓库根目录执行下列命令。计算提交为 `4161b53`，Python 3.13.5、NumPy 2.6.0，确定性计算无随机种子、策略训练或隐藏评估。输入和代码散列保存在 [checks.json](checks.json)。预览直接打开 [index.html](index.html) 即可。修改布局时另存版本，结果与文字结论须同步复核。

```sh
python -m experiments.arm_reach.v1.run
python -m pytest -q tests/test_arm_reach.py
```

仅重建网页时，在独立副本下把 Three.js 0.180.0 和 esbuild 0.25.10 安装到同一个 node_modules 目录，再执行 `PYTHON=python node experiments/arm_reach/v1/build.mjs /path/to/node_modules`。构建器先核对归档，随后将关节位置示意点及依赖打包到离线页面。

<a id="sources"></a>

## 来源与原件

- [UR10e / UR12e 名义连杆参数](https://www.universal-robots.com/articles/ur/application-installation/dh-parameters-for-calculations-of-kinematics-and-dynamics/)、[候选臂、滑台及接口资料](../../../library/assemblies/arm-v1.md#parts)。
- [PROTOCOL.md](PROTOCOL.md)、[checks.json](checks.json)、[kinematics.py](kinematics.py)、[run.py](run.py)、[ur12e-v1.js](../../../library/models/ur12e-v1.js)、[view.js](view.js)、[build.mjs](build.mjs)、[test_arm_reach.py](../../../tests/test_arm_reach.py)。
