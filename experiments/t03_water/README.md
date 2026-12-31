# T03 固液称量工作站 · 回放与版本记录

**[六轴臂三杯整站联测](../arm_station/v1/README.md)**　[逐单核对](../arm_station/v1/index.html)包含上秤、分液、换件复检和带液交付。

**[六轴臂移液与称量回放](../arm_metering/v1/index.html)**　[五种配置与误放行记录](../arm_metering/v1/README.md)采用固定接收天平，保留下列各版的独立成绩。

**[V5.2 双移液头与双端称量](v5/index.html)** 干粉正常关阀直返，异常时清理或隔离。甘油默认选正位移头，可切换空气置换头，比较精度、排废和耗时。[视频](v5/transfer.mp4) · [耗时与损耗对照](v5/README.md)

[v4 固液工作站](v4/index.html) 可调物性、切换 EP 管和烧杯，并查看取样与分配动作。[视频](v4/transfer.mp4) · [实物规格与仿真检查](v4/README.md)

纯水双路称量实验保留在 [v3 双路称量复核](v3/README.md)。下载 [water-station.html](v3/water-station.html) 后直接用浏览器打开。点击“首轮判定”可以比较主秤和参照读数，再切换 C 与 D 查看两种决策。

[版本选择](#versions) · [第一版记录](#v1) · [研究方案](../../docs/t03/README.md) · [全部实验](../README.md)

<a id="versions"></a>

## 选择要看的实验

| 版本 | 重点 | 回放与记录 |
|---|---|---|
| V5.2 | 甘油正位移与空气置换对照 | [交互版](v5/index.html) · [预览](v5/preview.png) · [报告](v5/README.md) |
| V5.1 | 干粉关阀与甘油慢吸，提交 64d8774 | [回归结果](v5/history/64d8774/checks.json) · [关节记录](v5/history/64d8774/kinematics.json) |
| V5 原版 | 常规清退与原甘油模型，对应提交 bb6fa29 | [基线结果](v5/history/bb6fa29/checks.json) · [关节记录](v5/history/bb6fa29/kinematics.json) |
| v4 | 六种预设、三轴运动、EP 管和烧杯 | [交互版](v4/index.html) · [图像](v4/preview.png) · [动作与检查](v4/README.md) |
| v3 | 双路复核、参照中断和共同偏差 | [回放](v3/water-station.html) · [验收](v3/README.md) · [冻结参数](v3/freeze.json) · [验证数据](v3/validation.csv) |
| v2 | 延迟取样、补加、超量回吸和废液缸 | [回放](v2/water-station.html) · [视频](v2/water-over.mp4) · [开发对照](v2/README.md) |
| v1 | 取样到检测的首个完整周期 | [回放](water-station.html) · [视频](water-normal.mp4) · [演示记录](record.json) |

首版程序和视频沿用本目录原路径。后续版本分别保存在 `v2/`、`v3/`、`v4/` 和 `v5/`。复现时按各版本的说明运行，使用单独副本保留原数据。

<a id="v1"></a>

## 第一版固定天平闭环演示

从 S1 来源杯吸水，横移到已放在固定天平上的 B1 烧杯，分配后读秤、补加、复核。[三维回放](water-station.html) 可直接用支持 WebGL 2 的本地浏览器打开。[正常流程视频](water-normal.mp4) 可离线观看。这里展示的是固定规则在简化模型中的行为，尚未运行 HL 搜索或实物实验。

[观看方式](#watch) · [三组结果](#outcomes) · [模型边界](#limits) · [复现与来源](#sources)

<a id="watch"></a>

## 在哪里看反馈决定

![移液头携带水样，从左侧 S1 向右侧固定天平上的 B1 烧杯移动](preview.png)

图为本次 [MP4](water-normal.mp4) 的 9.08 s 原帧，未裁切。蓝色水柱与液面帮助观察各处水量。橙色挂滴只在外壁故障中出现。

- 打开回放默认自动播放。点阶段名称可跳到去皮、取样、转移、分配、称量、补加或检测。空格切换播放，左右方向键可在画面获得焦点时前后移动约 0.5 s。
- “跟随”自动靠近吸取和分配位置。也可固定为全景、取样或称量。拖动滑块自动暂停。用 0.25× 观察滴落和天平响应的先后。
- 右栏上方是模拟仪表，图线从去皮后开始绘制。下方的水量核对来自评估端真值。补加判断只使用公开读数与检查状态。
- 点击“外壁挂液”或“给料超量”从头播放故障。给料超量不会触发补加。最后显示检测时的读数 2 秒，不继续采样。

<a id="outcomes"></a>

## 首轮三条轨迹观察到了什么

2026-12-31，公开开发种子 42，单次目标为 1,000 ± 10 mg。假设是在给料存在小偏差时，按稳定读数请求补加可达到容差，同时应阻止挂液和超量的错误放行。首次水样开发版本，每种条件一条，未调参搜索。固定反馈逻辑与模拟器同文件，提交 `e847c37`，完整文件和轨迹 SHA-256 见 [record.json](record.json)。

| 条件 | 首轮读数 mg | 请求补加 mg | 终态秤读数 mg | 器内真值 mg | 结论 |
|---|---:|---:|---:|---:|---|
| 正常补加 | 925 | 75 | 1,000 | 1,000.536 | 合格 |
| 外壁挂液 | 925 | 75 | 1,001 | 981.682 | 外壁附着 18.854 mg，器内不足 |
| 给料超量 | 1,049 | 0 | 1,048 | 1,048.800 | 超过上限，拒绝放行 |

来源为 [traces.json](traces.json) 和 [record.json](record.json)。每条轨迹取水 1,150 mg。正常轨迹有 149.464 mg 留在工具中，尚未做余水处置。外壁故障通过让末两份水偏向杯沿构造，超量故障通过提高给料增益构造。数值精度反映离散记账单位。三条轨迹不能用来估计实际设备精度或交付成功率。

<a id="limits"></a>

## 仿真覆盖了哪些物理过程

- [water_station.py](../../labbench/water_station.py) 用 MuJoCo 位置伺服推进三轴工具，物理步长 2 ms、记录频率 50 Hz。单次路径只使用 X、Z。工作台、杯体和天平固定，使用几何位置检查与行程约束。未实现容器抓放、柔性碰撞或整机标定。
- 水按近似密度 1 g/mL 换算圆柱液位。吸取量由简化给料模型产生，离开工具的水按离散水滴与重力下落延迟结算。显示的尖端和水滴是示意几何。未模拟真实流体、气腔压力、液面传感器、蒸发或润湿。
- [质量账本](../../labbench/gravimetry.py) 区分器内、在途、挂液和工具留存。秤读数含杯体皮重、器内与外壁载荷，经滞后、噪声和 1 mg 量化处理。最近 1 s 读数跨度不超过 2 mg 标为稳定。此处为模拟假设。
- 来源和 B1 身份预设，外壁检查由模拟附着量阈值产生，未训练检测器，也未用相机识别。终态另由仿真真值核对。策略与评估未做进程隔离，只用于工程演示。
- 下一项任务是把固定杯位换成独立的就位与身份检测，在同一组公开场景中测试错杯和工具接触秤盘导致的假增重。

<a id="sources"></a>

## 如何复跑

仅观看无需安装依赖。在项目根目录按[项目说明](../../README.md#start)安装 Python 环境后可单独运行测试。重新构建会更新当前目录下的轨迹和 HTML，保留历史数据时请在单独工作副本执行。

```sh
.venv/bin/python -m pytest -q tests/test_gravimetry.py tests/test_water_station.py
.venv/bin/python experiments/t03_water/export.py --seed 42
cd experiments/t03_water
npm ci
node build.mjs
```

可选视频导出需要本机 Chrome、Node.js 和 FFmpeg。执行 `node movie.mjs 0` 导出正常流程，参数 1 和 2 分别导出挂液和超量。命令拒绝覆盖同名 MP4，重建时先另存原件。正常视频为 1440 × 900、25 帧/秒、无声，包含 21.32 s 仿真和 2 s 结论展示。

- [研究预案](../../docs/t03/README.md) 与 [自动测试](../../tests/test_water_station.py) 说明任务边界和验证方式。
- [export.py](export.py) 导出数据。[scene.js](scene.js)、[player.js](player.js)、[layout.html](layout.html) 和 [build.mjs](build.mjs) 构建三维回放。[movie.mjs](movie.mjs) 按同一轨迹逐帧导出视频。依赖锁定在 [package-lock.json](package-lock.json)。
