# T03 v4 固液取样与转移工作站 · 六种预设完成 500 mg 仿真交付

2026-12-31，六种预设在固定来源杯与固定天平之间完成取样、转移、分配、读秤、补加和排余。液体默认进入 1.5 mL 微量离心管（EP 管），粉末进入 50 mL 烧杯。这里仅验证理想定位与简化物料模型中的动作和质量闭合，实物精度仍待测。

**[打开交互工作站](index.html)** · [看 21 秒视频](transfer.mp4) · [操作](#watch) · [实物规格](#hardware) · [材料](#media) · [结果](#checks) · [节料对照与换头方案](RESERVE.md) · [局限](#limits) · [复现与来源](#sources)

<a id="watch"></a>

## 怎么看一次完整交付？

下载 [index.html](index.html) 后，用支持 WebGL 2 的浏览器打开。选择材料，修改物性、接收容器和目标质量，点击“从头运行”。默认跟随镜头会在取样和接收时拉近。拖动画面可旋转，滚轮缩放，点击“跟随”恢复自动镜头。

点击底部阶段可跳到代表动作。需要核对多次往返时，拖动时间轴或打开“动作记录”，按结束时间查看每步的载量和天平读数。可导出已完成动作的 JSON。更改参数会重新规划，切换材料会重置目标。图中蓝色仅为显示水的液面。

![左上为全机，右上为吸取，左下为 EP 管接收，右下为氯化钠落入烧杯](preview.png)

图 1　[三维模型](model.js)按[动作轨迹](engine.js)绘制。两种工具分别在不同任务中使用，特写按画面缩放。视频将水和氯化钠各一次完整任务按 2 倍速串联，首尾停留供读数。

<a id="hardware"></a>

## 哪些尺寸来自实物？

| 部件与依据 | 模型采用的规格 | 尚未确定的部分 |
|---|---|---|
| [igus drylin DLE-FG-0001](https://www.igus.com/product/dle-fg-0001) | XY 工作范围 300 × 300 mm | 型材、滑块、连接件与安装位置为自定义几何 |
| [Hamilton ZEUS 规格表第 3 页](https://assets-oem.hamiltoncompany.com/File-Uploads/ZEUS_Specsheet_EN.pdf#page=3) | 折叠模块参考外廓 45 × 118 × 337 mm，Z 行程 180 mm，驱动量程 1–1,000 µL | 70 mm 枪头和安装方式为示意。驱动下限不能代表同一支大容量枪头的可用精度 |
| [Eppendorf Safe-Lock 技术图第 1 页](https://www.eppendorf.com/product-media/doc/en/140027_Technical-Data/Eppendorf_Consumables_Technical-data_Safe-Lock-Tube-15-mL_Safe-Lock-15-mL-technical-drawing.pdf#page=1) | 1.5 mL，管高 38.9 mm，外径 10.8 mm，内径 8.7 mm | 内部以 17 mm 锥台接直筒近似，管架另行设计。盖子预先打开 |
| [DWK DURAN 211061706](https://www.dwk.com/duran-beaker-low-form-with-spout-50-ml-211061706) | 50 mL 低型烧杯，外径 42 mm，高 60 mm | 内径假设 38 mm。刻线仅用于展示 |
| [METTLER TOLEDO WXS204S/15](https://www.mt.com/ca/en/home/products/Industrial_Weighing_Solutions/high-precision-weigh-sensors/weigh-module-wxs204s-15-11121023.html)及[秤盘图第 2 页](https://www.mt.com/dam/product_organizations/industry/apw/product_specific/wx/datasheets/30313184_A_MAR_DS_WXS20x_en.pdf#page=2) | 参考模块 127 × 213 × 70 mm，秤盘直径 50 mm，量程 220 g，分度 0.1 mg | 屏幕与台座为可视化设计。未验证去皮后的总载荷和动态称量精度 |
| [Sampling Systems PowderThief 1030AT-100 规格表](https://sampling.com/download/specification_sheets/1030AT_spec_sheet.pdf#page=1) | 仅引用 1 mL 容量与 12.5 mm 杆身直径 | 原件为长杆手动取样器。短头、开闭和自动给料是概念设计 |

三轴均为直线关节。以工作区左前角为原点，X 向右、Y 向后，Z 为工具尖端离台高度。来源、接收、废料中心分别位于 (55, 132)、(215, 173)、(121, 49) mm。横移前将尖端提升至 167 mm。模型使用五次插值，水平速度上限 260 mm/s，竖直上限 150 mm/s，加速度上限 800 mm/s²。这些是[演示设定](engine.js)，整机负载、刚度和接口兼容性尚未校核。

<a id="media"></a>

## 密度和黏度怎样影响动作？

同样的质量目标下，目标体积（µL）等于质量（mg）除以密度（g/mL）。液体黏度增加会延长取样与分配时间，并影响单次交付量。粉末采用松装堆积密度，流动系数越小，模型的充填效率越低。流动系数为无量纲仿真参数，全部取值都需标定。

| 预设 | 密度或堆积密度（g/mL） | 动力黏度（mPa·s）或流动系数 | 依据 |
|---|---:|---:|---|
| 水 | 0.9982 | 1.002 | [NIST 水密度](https://nvlpubs.nist.gov/nistpubs/jres/048/1/V48.N01.A01.pdf#page=24)与[EUNCL 黏度表](https://www.euncl.org/about-us/assay-cascade/PDFs/Prescreening/EUNCL-PCC-001.pdf#page=9)，参考 20 °C |
| PBS 1× | 1.01 | 1.023 | [PBS 产品数据](https://severnbiotech.com/wp-content/uploads/2025/06/Phosphate-Buffered-Saline-PBS-1X-pH-7-4_GB_sds.pdf#page=4)与上表 EUNCL 参考值，非同一批次 |
| 甘油 | 1.26 | 1,412 | [ITW Reagents 甘油数据表](https://www.itwreagents.com/download_file/sds/A2926/gb/sds_A2926_en.pdf#page=5)，参考 20 °C |
| 氯化钠 | 1.14 | 0.88 | [氯化钠样品堆积密度](https://www.armansina.com/wp-content/uploads/2023/12/Sodium-chloride-Extra-pure-1.pdf#page=1)，流动系数假设 |
| 酵母干粉 | 0.65 | 0.68 | 惰性颗粒代理，两项均为假设 |
| 酵母培养基干粉 | 0.55 | 0.55 | 惰性颗粒代理，两项均为假设 |

来源杯初装体积为 36 mL。演示允许 100–2,000 mg 目标。EP 管工作上限暂设 1,200 µL，超出后需换用烧杯。粉末头大于管口，界面只开放烧杯。所有样品均为数值模拟。

<a id="checks"></a>

## 六个默认任务做到了什么？

开发假设是同一套分段给料规则能根据稳定秤读数校正下一次给料，并在工具余量不足时重新取样。每个任务最多分配 24 次。按目标质量的 ±0.2% 同时核对稳定读数和接收账本，500 mg 对应 ±1 mg。此处的账本记录模拟物料流向，不能充当独立实物传感器。

| 500 mg 预设任务 | 取样次数 | 分配次数 | 接收账本（mg） | 天平（mg） | 排余（mg） | 仿真时间（s） |
|---|---:|---:|---:|---:|---:|---:|
| 水 → EP 管 | 1 | 3 | 499.954 | 500.0 | 76.156 | 16.93 |
| PBS → EP 管 | 1 | 3 | 500.015 | 500.0 | 75.830 | 16.91 |
| 甘油 → EP 管 | 1 | 3 | 500.006 | 500.0 | 61.447 | 21.63 |
| 氯化钠 → 烧杯 | 1 | 3 | 499.920 | 499.9 | 45.148 | 16.42 |
| 酵母干粉代理 → 烧杯 | 1 | 3 | 499.920 | 499.9 | 12.152 | 18.88 |
| 培养基干粉代理 → 烧杯 | 2 | 4 | 500.020 | 500.0 | 5.371 | 28.88 |

表 1　数据来自 [checks.json](checks.json)。账本保留三位小数便于查算，不能解读为仪表精度。来源减少量等于工具载量、接收量和废料量之和。当前模型假设在途损失为零。

- [开发回归](test.mjs)覆盖 59 个有效的预设、质量和容器组合，另扫过 676 个有效物性组合，均通过。两组有重叠。无随机种子、训练或独立盲测，不能据此估算部署成功率。
- 开发时发现 100 mg 甘油补加小于最小行程、100 mg 氯化钠边界舍入误拒。物性扫描初版另有 13 个失败，涉及秤读数舍入和轻质粉末反复排不空。现已预留半个显示分度，修正最小补加判断和边界比较，并将粉末开门时长与剩余载量分开计算。判定容差和分配次数上限保持不变。
- [MuJoCo 关节记录](kinematics.json)覆盖六条默认轨迹，按 100 Hz 及末帧检查 11,973 个姿态。三轴行程符合限制，简化碰撞体没有发生接触。六次人为穿入来源杯沿的检查都触发了碰撞检测。这里只做正运动学和离散姿态检查。

<a id="limits"></a>

## 哪些环节还不能用于实物？

工作站按已知坐标和预置物性规划，来源与接收器已放好，切换工具发生在任务开始前。尚未模拟自动换头、搬放容器、传感器定位、气泡、挂液、粉末架桥或真实流体和颗粒动力学。粉末超量会停止，液体回吸仅在模型允许时尝试。天平读数由质量账本加简化响应生成，未模拟独立仪表故障。

本版与 [v3 纯水双路复核](../v3/README.md)和 [P4.1 分配实验](../../t03_precision/p4/README.md)分别归档。P4.1 从工具已装料开始，其独立验证结果不适用于本版。下一步先由仿真维护者加入容器偏位、枪头偏摆与接触假重，验证系统能否在错误接收或虚假称量时阻止交付。实物执行需要另行授权。

<a id="sources"></a>

## 如何复现和核对来源？

在仓库根目录准备好 Node.js 22、Chrome、FFmpeg 和包含 MuJoCo 3.17.0 的 Python 环境。前端版本由 [package-lock.json](../package-lock.json) 固定。以下命令将检查结果和视频另存至临时目录。

```sh
npm ci --prefix experiments/t03_water
cd experiments/t03_water/v4
out=$(mktemp -d)
node build.mjs
node test.mjs > "$out/checks.json"
../../../.venv/bin/python verify.py > "$out/kinematics.json"
node preview.mjs "$out/preview.png"
node movie.mjs "$out/transfer.mp4"
```

- [engine.js](engine.js) 定义模型与策略，SHA-256 见 [checks.json](checks.json)。[test.mjs](test.mjs) 和 [verify.py](verify.py) 生成开发记录。
- [layout.html](layout.html)、[player.js](player.js)、[model.js](model.js) 经 [build.mjs](build.mjs) 打包为 [index.html](index.html)。[preview.mjs](preview.mjs) 验证控件与导出并生成预览，[movie.mjs](movie.mjs) 生成视频。
- 厂家技术图、产品数据表与取值分别列在[实物规格](#hardware)和[材料表](#media)。[返回工作站版本目录](../README.md)。
